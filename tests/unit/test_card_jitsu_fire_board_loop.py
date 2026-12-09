"""Card-Jitsu Fire mat → arena board XT loop (``cjms`` / ``gz`` / ``zm``).

Clean-room: Timeline + Club Penguin wiki Fire board primary; MIT Houdini
secondary. Exercises AS2 + AS3 session capability on the shared match path.
"""

from __future__ import annotations

import pytest

from timesio.domain.match_rules.card_jitsu_fire import (
    CARD_JITSU_FIRE_ARENA_EXT_ID,
    DOJO_FIRE_EXT_ID,
    FIRE_MAT_WADDLE_IDS,
    CardJitsuFireMatchRules,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import Capability, ConnectionPhase, MatchPhase, MatchRulesKey
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import (
    CardJitsuFireGameMovePacket,
    StartCardJitsuFireMatchPacket,
)
from timesio.protocol.router import HandlerDeps


def _player(
    pid: int,
    *,
    capability: Capability = Capability.AS3,
    color: int = 1,
    ninja_rank: int = 0,
) -> PlayerRuntime:
    return PlayerRuntime(
        penguin_id=pid,
        nickname=f"p{pid}",
        capability=capability,
        color=color,
        ninja_rank=ninja_rank,
    )


def test_fire_game_move_packet_is_subtoken_first() -> None:
    assert (
        CardJitsuFireGameMovePacket(subtoken="is", args=(0, 3)).encode()
        == "%xt%zm%is%0%3%"
    )
    assert (
        CardJitsuFireGameMovePacket(
            subtoken="sb",
            args=("bt", "0,1", "f"),
        ).encode()
        == "%xt%zm%sb%bt%0,1%f%"
    )


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_fire_mat_board_loop_is_cb_cc(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    waddle_id = FIRE_MAT_WADDLE_IDS[0]
    a = memory_session("a", _player(1, capability=capability, color=1, ninja_rank=4))
    b = memory_session("b", _player(2, capability=capability, color=2, ninja_rank=0))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    await engine.rooms.join(a, DOJO_FIRE_EXT_ID)
    await engine.rooms.join(b, DOJO_FIRE_EXT_ID)

    first = await engine.matches.join_waddle(a, waddle_id)
    assert not isinstance(first, MatchError)
    second = await engine.matches.join_waddle(b, waddle_id)
    assert not isinstance(second, MatchError)
    assert second.started is True

    mat = engine.matches.get(waddle_id)
    assert mat is not None
    assert mat.phase is MatchPhase.ACTIVE
    assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU_FIRE.value
    # Deterministic spin for the active match (cw from tile 0 → fire tile 3).
    inner = mat.rules
    while hasattr(inner, "inner"):
        inner = inner.inner  # type: ignore[attr-defined]
    assert isinstance(inner, CardJitsuFireMatchRules)
    inner.spin_chooser = lambda: 3
    CardJitsuFireMatchRules._spin(inner, mat.state)

    expected_cjms = StartCardJitsuFireMatchPacket(
        waddle_id=waddle_id,
        arena_ext_id=CARD_JITSU_FIRE_ARENA_EXT_ID,
        stamp_room_ext_id=-CARD_JITSU_FIRE_ARENA_EXT_ID,
        mode=2,
        colors=(1, 2),
        belts=(4, 0),
        penguin_ids=(1, 2),
    ).encode()
    assert expected_cjms in a.outbound

    a.outbound.clear()
    b.outbound.clear()
    router = build_world_router()
    deps_a = HandlerDeps().bind(a, engine)
    deps_b = HandlerDeps().bind(b, engine)

    ok_gz = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gz%-1%"),
        deps_a,
        session=a,
    )
    assert ok_gz
    gz_lines = [line for line in a.outbound if line.startswith("%xt%gz%")]
    assert gz_lines
    # Seat-private deck CSV is the last gz field.
    assert gz_lines[0].rstrip("%").split("%")[-1]

    a.outbound.clear()
    b.outbound.clear()
    ok_is = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%is%2%"),
        deps_a,
        session=a,
    )
    assert ok_is
    expected_is = CardJitsuFireGameMovePacket(subtoken="is", args=(0, 2)).encode()
    assert expected_is in a.outbound
    assert expected_is in b.outbound

    a.outbound.clear()
    b.outbound.clear()
    ok_cb = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%cb%3%"),
        deps_a,
        session=a,
    )
    assert ok_cb
    assert any(line.startswith("%xt%zm%ub%") for line in a.outbound)
    assert any(line.startswith("%xt%zm%sb%bt%") for line in a.outbound)

    a.outbound.clear()
    b.outbound.clear()
    # Force playable fire cards for both seats.
    mat.state["decks"] = {
        0: [{"id": 1, "element": "f", "value": 9}]
        + [{"id": i, "element": "w", "value": 1} for i in range(2, 6)],
        1: [{"id": 10, "element": "f", "value": 3}]
        + [{"id": i, "element": "w", "value": 1} for i in range(11, 15)],
    }
    ok_cc_a = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%cc%0%"),
        deps_a,
        session=a,
    )
    assert ok_cc_a
    ok_cc_b = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%cc%0%"),
        deps_b,
        session=b,
    )
    assert ok_cc_b
    assert any(line.startswith("%xt%zm%rb%") for line in a.outbound)
    assert any(line.startswith("%xt%zm%rb%") for line in b.outbound)
    assert mat.state["energies"][0] == 6
    assert mat.state["energies"][1] == 5
