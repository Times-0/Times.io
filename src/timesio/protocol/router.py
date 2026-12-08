"""Typed packet router: FastAPI-style signature inspection + Pydantic bodies."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Collection, Mapping
from dataclasses import dataclass, field
from typing import Annotated, Any, get_args, get_origin, get_type_hints

from pydantic import BaseModel, ValidationError

from timesio.enums import Capability, ConnectionPhase
from timesio.errors import FeatureNotAvailable
from timesio.protocol.codec import DecodedPacket

HandlerFn = Callable[..., Awaitable[Any]]

# XT actions accepted (handled or silently ignored) before j#js enables full XT.
PRE_JS_HANDLED: frozenset[str] = frozenset({"j#js", "u#h"})
PRE_JS_IGNORABLE: frozenset[str] = frozenset(
    {
        "r#cdu",  # dig cooldown early fire
        "t#ou",  # ignore-until-ready stubs clients may send
    }
)


class FromPacket:
    """Annotation marker: build this Pydantic model from XT args (like FastAPI Body)."""


@dataclass(slots=True)
class HandlerDeps:
    """Injectable services for typed handlers (Session + domain engines)."""

    values: dict[type[Any], Any] = field(default_factory=dict)

    def bind(self, *objects: object) -> HandlerDeps:
        for obj in objects:
            self.values[type(obj)] = obj
            for base in type(obj).__mro__:
                if base is object:
                    continue
                self.values.setdefault(base, obj)
        return self

    def get(self, annotation: type[Any]) -> Any | None:
        return self.values.get(annotation)


@dataclass(slots=True)
class _ParamPlan:
    name: str
    kind: str  # "body" | "inject" | "packet"
    annotation: type[Any]


@dataclass(slots=True)
class _RegisteredHandler:
    fn: HandlerFn
    params: list[_ParamPlan]
    body_model: type[BaseModel] | None
    capabilities: frozenset[Capability] | None


def _unwrap_annotated(annotation: Any) -> tuple[Any, tuple[Any, ...]]:
    if get_origin(annotation) is Annotated:
        args = get_args(annotation)
        return args[0], tuple(args[1:])
    return annotation, ()


def _is_basemodel(annotation: Any) -> bool:
    return isinstance(annotation, type) and issubclass(annotation, BaseModel)


def _is_packet_body(name: str, annotation: Any, markers: tuple[Any, ...]) -> bool:
    if not _is_basemodel(annotation):
        return False
    if name == "body":
        return True
    return any(m is FromPacket or isinstance(m, FromPacket) for m in markers)


def _plan_handler(
    fn: HandlerFn,
    *,
    capabilities: Collection[Capability] | None,
) -> _RegisteredHandler:
    hints = get_type_hints(fn, include_extras=True)
    signature = inspect.signature(fn)
    params: list[_ParamPlan] = []
    body_model: type[BaseModel] | None = None

    for name, param in signature.parameters.items():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        raw = hints.get(name, Any)
        annotation, markers = _unwrap_annotated(raw)

        if annotation is DecodedPacket:
            params.append(_ParamPlan(name=name, kind="packet", annotation=DecodedPacket))
            continue

        if _is_packet_body(name, annotation, markers):
            if body_model is not None:
                raise TypeError(f"{fn.__name__}: only one Pydantic body parameter allowed")
            body_model = annotation
            params.append(_ParamPlan(name=name, kind="body", annotation=annotation))
            continue

        params.append(_ParamPlan(name=name, kind="inject", annotation=annotation))

    caps = frozenset(capabilities) if capabilities is not None else None
    return _RegisteredHandler(fn=fn, params=params, body_model=body_model, capabilities=caps)


def body_from_packet(model: type[BaseModel], packet: DecodedPacket) -> BaseModel:
    """Map XT args (and optional room_id) onto a Pydantic body by field order."""
    fields = list(model.model_fields.keys())
    data: dict[str, Any] = {}
    arg_i = 0
    for name in fields:
        if name == "room_id" and packet.room_id is not None:
            data[name] = packet.room_id
            continue
        if arg_i < len(packet.args):
            data[name] = packet.args[arg_i]
            arg_i += 1
    return model.model_validate(data)


def session_capability(session: Any) -> Capability | None:
    player = getattr(session, "player", None)
    if player is None:
        return None
    return getattr(player, "capability", None)


@dataclass
class PacketRouter:
    """Maps ``(phase, action)`` → typed async handler with DI by annotations."""

    _handlers: dict[tuple[ConnectionPhase, str], _RegisteredHandler] = field(default_factory=dict)

    def register(
        self,
        phase: ConnectionPhase,
        action: str,
        handler: HandlerFn,
        *,
        capabilities: Collection[Capability] | None = None,
    ) -> None:
        self._handlers[(phase, action)] = _plan_handler(handler, capabilities=capabilities)

    def on(
        self,
        phase: ConnectionPhase,
        action: str,
        *,
        capabilities: Collection[Capability] | None = None,
    ) -> Callable[[HandlerFn], HandlerFn]:
        """Decorator: ``@router.on(ConnectionPhase.WORLD, "j#jr")``."""

        def decorator(fn: HandlerFn) -> HandlerFn:
            self.register(phase, action, fn, capabilities=capabilities)
            return fn

        return decorator

    def get(self, phase: ConnectionPhase, action: str) -> HandlerFn | None:
        registered = self._handlers.get((phase, action))
        return registered.fn if registered is not None else None

    def allow_pre_js(self, action: str) -> bool:
        """True when the action is handled or intentionally ignored before XT enable."""
        return action in PRE_JS_HANDLED or action in PRE_JS_IGNORABLE

    async def dispatch(
        self,
        phase: ConnectionPhase,
        packet: DecodedPacket,
        deps: HandlerDeps | Mapping[type[Any], Any] | None = None,
        *,
        session: Any | None = None,
    ) -> bool:
        action = packet.action
        if action is None:
            return False

        # Phase machine: before j#js, only whitelist / ignorable XT is accepted.
        if phase is ConnectionPhase.WORLD_PRE_JS:
            if action in PRE_JS_IGNORABLE and (phase, action) not in self._handlers:
                return True  # consumed (ignored)
            if action not in PRE_JS_HANDLED and (phase, action) not in self._handlers:
                return True  # ignore unknown early XT (do not disconnect)

        registered = self._handlers.get((phase, action))
        if registered is None:
            return False

        if registered.capabilities is not None and session is not None:
            cap = session_capability(session)
            if cap is None or cap not in registered.capabilities:
                required = ",".join(sorted(c.value for c in registered.capabilities))
                raise FeatureNotAvailable(action, required)

        bag = deps if isinstance(deps, HandlerDeps) else HandlerDeps()
        if isinstance(deps, Mapping) and not isinstance(deps, HandlerDeps):
            bag = HandlerDeps(values=dict(deps))
        if session is not None:
            bag.bind(session)

        kwargs: dict[str, Any] = {}
        for plan in registered.params:
            if plan.kind == "packet":
                kwargs[plan.name] = packet
            elif plan.kind == "body":
                assert registered.body_model is not None
                try:
                    kwargs[plan.name] = body_from_packet(registered.body_model, packet)
                except ValidationError:
                    return False
            else:
                injected = bag.get(plan.annotation)
                if injected is None:
                    raise TypeError(
                        f"missing dependency {plan.annotation!r} for handler "
                        f"{registered.fn.__name__}.{plan.name}"
                    )
                kwargs[plan.name] = injected

        await registered.fn(**kwargs)
        return True
