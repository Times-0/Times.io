"""Ignore / block-list XT handlers: ``n#gn`` / ``n#an`` / ``n#rn``."""

from __future__ import annotations

import pytest

from timesio.domain.ignore import IgnoreService, MemoryIgnoreStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    IgnoreAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.adapters.ignore import ignore_row_token
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    AddIgnoreBody,
    RemoveIgnoreBody,
    build_world_router,
    ignore_router,
)
from timesio.protocol.packets import (
    AddIgnorePacket,
    GetIgnoreListPacket,
    RemoveIgnorePacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
    ignore = IgnoreService(store=MemoryIgnoreStore())
    ignore.bind_nicknames({2: "p2", 3: "p3", 4: "p4"})
    return WorldEngine(world_id="1", capacity=50, ignore=ignore)


def test_ignore_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.IGNORE, IgnoreAction.GET_IGNORE) == "n#gn"
    assert xt_action_key(XtCategory.IGNORE, IgnoreAction.ADD_IGNORE) == "n#an"
    assert xt_action_key(XtCategory.IGNORE, IgnoreAction.REMOVE_IGNORE) == "n#rn"
    assert XtCategory.NINJA == "ni"

    add = body_from_packet(AddIgnoreBody, decode_packet("%xt%n%an%-1%2%"))
    assert isinstance(add, AddIgnoreBody)
    assert add.ignored_id == 2

    remove = body_from_packet(RemoveIgnoreBody, decode_packet("%xt%n%rn%-1%2%"))
    assert isinstance(remove, RemoveIgnoreBody)
    assert remove.ignored_id == 2


def test_ignore_packets_encode() -> None:
    assert GetIgnoreListPacket(rows=(), room_id=-1).encode() == "%xt%gn%-1%"
    assert GetIgnoreListPacket(rows=("2|bob",), room_id=5).encode() == "%xt%gn%5%2|bob%"
    assert (
        AddIgnorePacket(ignored_id=2, nickname="bob", room_id=1).encode()
        == "%xt%an%1%2%bob%"
    )
    assert RemoveIgnorePacket(ignored_id=2, room_id=-1).encode() == "%xt%rn%-1%2%"


def test_ignore_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert ignore_router.prefix is XtCategory.IGNORE
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "n#gn" in keys
    assert "n#an" in keys
    assert "n#rn" in keys


@pytest.mark.asyncio
async def test_list_add_remove_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.ignore is not None
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%n%gn%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetIgnoreListPacket(rows=(), room_id=-1).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%n%an%-1%2%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == AddIgnorePacket(
            ignored_id=2,
            nickname="p2",
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%n%gn%-1%"),
            deps,
            session=session,
        )
        assert ok
        rows = await engine.ignore.list_ignore(1)
        assert session.outbound[-1] == GetIgnoreListPacket(
            rows=(ignore_row_token(rows[0]),),
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%n%an%-1%2%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound == []

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%n%rn%-1%2%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == RemoveIgnorePacket(
            ignored_id=2,
            room_id=-1,
        ).encode()
        assert await engine.ignore.is_ignored(1, 2) is False


@pytest.mark.asyncio
async def test_add_uses_online_nickname() -> None:
    engine = _engine()
    assert engine.ignore is not None
    engine.ignore.nicknames.clear()

    owner = _player(1)
    target = _player(2, nickname="OnlineBob")
    owner_session = memory_session("owner", owner)
    target_session = memory_session("target", target)
    await engine.attach_session(owner_session, owner)
    await engine.attach_session(target_session, target)
    owner_session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(owner_session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%n%an%-1%2%"),
        deps,
        session=owner_session,
    )
    assert ok
    assert owner_session.outbound[-1] == AddIgnorePacket(
        ignored_id=2,
        nickname="OnlineBob",
        room_id=-1,
    ).encode()


@pytest.mark.asyncio
async def test_add_unknown_and_remove_missing_silent() -> None:
    engine = _engine()
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%n%an%-1%99%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%n%rn%-1%99%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []
