"""Typed packet router: FastAPI-style ``@router.on`` + optional class handlers."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from types import UnionType
from typing import Annotated, Any, Union, get_args, get_origin, get_type_hints

from pydantic import BaseModel, ValidationError

from timesio.enums import (
    BuddyAction,
    Capability,
    ConnectionPhase,
    EpfAction,
    IglooAction,
    IgnoreAction,
    InventoryAction,
    JoinAction,
    JumpAction,
    MailAction,
    MessageAction,
    ModerationToolAction,
    MusicTrackAction,
    NinjaAction,
    PartyAction,
    PuffleAction,
    RedeemAction,
    RefreshAction,
    SettingAction,
    StampAction,
    TableAction,
    ToyAction,
    TransformAction,
    UserAction,
    WaddleAction,
    WaddleGameAction,
    XtAction,
    XtCategory,
    xt_action_key,
)
from timesio.errors import FeatureNotAvailable
from timesio.protocol.codec import DecodedPacket

HandlerFn = Callable[..., Awaitable[Any]]
ActionRef = str | XtAction

# XT actions accepted (handled or silently ignored) before j#js enables full XT.
PRE_JS_HANDLED: frozenset[str] = frozenset(
    {
        xt_action_key(XtCategory.JOIN, JoinAction.JOIN_SERVER),
        xt_action_key(XtCategory.USER, UserAction.HEARTBEAT),
    }
)
PRE_JS_IGNORABLE: frozenset[str] = frozenset(
    {
        "r#cdu",  # dig cooldown early fire (feature-deferred category)
        "t#ou",  # ignore-until-ready stubs clients may send
    }
)

_CATEGORY_FOR_ACTION: dict[type[XtAction], XtCategory] = {
    JoinAction: XtCategory.JOIN,
    UserAction: XtCategory.USER,
    MessageAction: XtCategory.MESSAGE,
    WaddleAction: XtCategory.WADDLE,
    WaddleGameAction: XtCategory.WADDLE_GAME,
    TableAction: XtCategory.TABLE,
    ModerationToolAction: XtCategory.MODERATION,
    RefreshAction: XtCategory.REFRESH,
    RedeemAction: XtCategory.REDEEM,
    PuffleAction: XtCategory.PUFFLE,
    IglooAction: XtCategory.IGLOO,
    InventoryAction: XtCategory.INVENTORY,
    SettingAction: XtCategory.SETTING,
    MailAction: XtCategory.MAIL,
    BuddyAction: XtCategory.BUDDY,
    IgnoreAction: XtCategory.IGNORE,
    StampAction: XtCategory.STAMP,
    EpfAction: XtCategory.EPF,
    ToyAction: XtCategory.TOY,
    NinjaAction: XtCategory.NINJA,
    JumpAction: XtCategory.JUMP,
    PartyAction: XtCategory.PARTY,
    TransformAction: XtCategory.TRANSFORM,
    MusicTrackAction: XtCategory.MUSIC_TRACK,
}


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


def _union_args(annotation: Any) -> tuple[Any, ...]:
    origin = get_origin(annotation)
    if origin is Union or origin is UnionType:
        return get_args(annotation)
    return ()


def _resolve_injection(bag: HandlerDeps, annotation: Any) -> Any | None:
    """Resolve DI for concrete types and ``T | None`` optional injections."""
    union = _union_args(annotation)
    if union:
        concrete = [arg for arg in union if arg is not type(None)]
        for arg in concrete:
            if isinstance(arg, type):
                found = bag.get(arg)
                if found is not None:
                    return found
        if type(None) in union:
            return None
        return None
    if isinstance(annotation, type):
        return bag.get(annotation)
    return None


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
        if name == "self":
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


def _as_phases(
    phases: Sequence[ConnectionPhase] | ConnectionPhase | None,
    default: tuple[ConnectionPhase, ...],
) -> tuple[ConnectionPhase, ...]:
    if phases is None:
        return default
    if isinstance(phases, ConnectionPhase):
        return (phases,)
    return tuple(phases)


@dataclass
class PacketRouter:
    """Category-aware router: default phases on the router, typed ``@on``, raw escape."""

    prefix: XtCategory | str | None = None
    phases: tuple[ConnectionPhase, ...] = (
        ConnectionPhase.WORLD_PRE_JS,
        ConnectionPhase.WORLD,
    )
    _handlers: dict[tuple[ConnectionPhase, str], _RegisteredHandler] = field(default_factory=dict)

    def _prefix_token(self) -> str | None:
        if self.prefix is None:
            return None
        return self.prefix.value if isinstance(self.prefix, XtCategory) else self.prefix

    def resolve_action(self, action: ActionRef) -> str:
        """Resolve enum / short / full action to the dispatch key (e.g. ``j#jr``)."""
        if isinstance(action, XtAction):
            owner_cat = _CATEGORY_FOR_ACTION.get(type(action))
            prefix = self._prefix_token()
            if owner_cat is not None and prefix is not None and owner_cat.value != prefix:
                raise TypeError(
                    f"{type(action).__name__}.{action.name} does not belong on "
                    f"prefix={prefix!r} router"
                )
            if prefix is None:
                if owner_cat is None:
                    raise TypeError(f"cannot resolve {action!r} without router prefix")
                return xt_action_key(owner_cat, action)
            return xt_action_key(prefix, action)

        text = action
        if "#" in text:
            prefix = self._prefix_token()
            if prefix is not None and not text.startswith(f"{prefix}#"):
                raise TypeError(f"raw action {text!r} does not match router prefix {prefix!r}")
            return text
        prefix = self._prefix_token()
        if prefix is None:
            raise TypeError(f"short action {text!r} requires router prefix")
        return xt_action_key(prefix, text)

    def register(
        self,
        action: ActionRef,
        handler: HandlerFn,
        *,
        phases: Sequence[ConnectionPhase] | ConnectionPhase | None = None,
        phase: ConnectionPhase | None = None,
        capabilities: Collection[Capability] | None = None,
    ) -> None:
        """Register ``handler`` for ``action`` (enum or raw string escape hatch)."""
        if phase is not None and phases is not None:
            raise TypeError("pass only one of phase= or phases=")
        resolved = self.resolve_action(action)
        planned = _plan_handler(handler, capabilities=capabilities)
        for p in _as_phases(phase if phase is not None else phases, self.phases):
            self._handlers[(p, resolved)] = planned

    def on(
        self,
        action: ActionRef,
        *,
        phases: Sequence[ConnectionPhase] | ConnectionPhase | None = None,
        phase: ConnectionPhase | None = None,
        capabilities: Collection[Capability] | None = None,
    ) -> Callable[[HandlerFn], HandlerFn]:
        """Decorator: ``@router.on(JoinAction.JOIN_ROOM)`` (uses router default phases)."""

        def decorator(fn: HandlerFn) -> HandlerFn:
            self.register(
                action,
                fn,
                phases=phases,
                phase=phase,
                capabilities=capabilities,
            )
            return fn

        return decorator

    def add_handler(
        self,
        handler: Any,
        *,
        phases: Sequence[ConnectionPhase] | ConnectionPhase | None = None,
        capabilities: Collection[Capability] | None = None,
    ) -> None:
        """Optional class-style handler: instance/class with ``action`` + async ``__call__``."""
        instance = handler() if isinstance(handler, type) else handler
        action = getattr(instance, "action", None)
        if action is None:
            raise TypeError(f"{type(instance)!r} missing action attribute")
        unbound = type(instance).__call__
        if not inspect.iscoroutinefunction(unbound):
            raise TypeError(f"{type(instance)!r}.__call__ must be async")

        async def _invoke(**kwargs: Any) -> Any:
            return await instance(**kwargs)

        # Plan signature from unbound ``__call__`` (skips ``self``).
        planned = _plan_handler(unbound, capabilities=None)
        _invoke.__name__ = getattr(unbound, "__name__", type(instance).__name__)
        # Re-plan against wrapper is wrong for DI; register planned manually.
        handler_phases = phases if phases is not None else getattr(instance, "phases", None)
        handler_caps = (
            capabilities if capabilities is not None else getattr(instance, "capabilities", None)
        )
        caps = frozenset(handler_caps) if handler_caps is not None else planned.capabilities
        registered = _RegisteredHandler(
            fn=_invoke,
            params=planned.params,
            body_model=planned.body_model,
            capabilities=caps,
        )
        resolved = self.resolve_action(action)
        for p in _as_phases(handler_phases, self.phases):
            self._handlers[(p, resolved)] = registered

    def include_router(self, other: PacketRouter) -> None:
        """Manually mount another router's registrations (no auto-discovery)."""
        for key, registered in other._handlers.items():
            self._handlers[key] = registered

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
                injected = _resolve_injection(bag, plan.annotation)
                if injected is None and type(None) not in _union_args(plan.annotation):
                    raise TypeError(
                        f"missing dependency {plan.annotation!r} for handler "
                        f"{registered.fn.__name__}.{plan.name}"
                    )
                kwargs[plan.name] = injected

        await registered.fn(**kwargs)
        return True
