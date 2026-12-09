"""Card-Jitsu Dojo mat → active match XT loop (``jt`` → ``jz`` → ``zm``).

Clean-room: Timeline Card-Jitsu ``joinGame`` / ``sz CardJitsu`` / ``zm`` pick
+ Club Penguin wiki color-bank wins as primary; MIT Houdini Card-Jitsu
secondary. Architecture mirrors Find Four / Mancala :class:`TableService`
loops (mats ``310–313`` @ Dojo Court ``320``). No GPL Timeline source.
"""

from __future__ import annotations

import pytest

from timesio.domain.card_jitsu import DOJO_COURT_EXT_ID, DOJO_MAT_TABLE_IDS
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.table import table_game_wire_name
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MatchPhase,
    MatchRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import (
    CloseTableGamePacket,
    GameMovePacket,
    GameOverPacket,
    JoinTableGamePacket,
    StartTableGamePacket,
    UpdateTableGamePacket,
    UpdateTablePacket,
)
from timesio.protocol.router import HandlerDeps

DOJO_INTERNAL = DOJO_COURT_EXT_ID
CARD_JITSU_TABLE_ID = DOJO_MAT_TABLE_IDS[0]  # 310


def _player(pid: int, *, capability: Capability = Capability.AS3) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", capability=capability)


def test_card_jitsu_table_game_wire_name() -> None:
    assert table_game_wire_name(MatchRulesKey.CARD_JITSU.value) == "CardJitsu"
    assert StartTableGamePacket(game_name="CardJitsu").encode() == "%xt%sz%CardJitsu%"
    assert (
        GameMovePacket(
            room_id=DOJO_INTERNAL,
            seat_index=0,
            move="pick|f|5|b",
        ).encode()
        == "%xt%zm%320%0%pick|f|5|b%"
    )
    assert (
        GameMovePacket(
            room_id=DOJO_INTERNAL,
            seat_index=1,
            move="deal",
        ).encode()
        == "%xt%zm%320%1%deal%"
    )
    assert (
        GameMovePacket(
            room_id=DOJO_INTERNAL,
            seat_index=0,
            move=("deal", "1|1|f|3|b|0", "2|2|f|5|r|0"),
        ).encode()
        == "%xt%zm%320%0%deal%1|1|f|3|b|0%2|2|f|5|r|0%"
    )
    assert (
        GameMovePacket(
            room_id=DOJO_INTERNAL,
            seat_index=0,
            move=("pick", 3),
        ).encode()
        == "%xt%zm%320%0%pick%3%"
    )
    assert (
        GameMovePacket(
            room_id=DOJO_INTERNAL,
            seat_index=0,
            move=("power", 1, 1),
        ).encode()
        == "%xt%zm%320%0%power%1%1%"
    )
    assert (
        GameMovePacket(
            room_id=DOJO_INTERNAL,
            seat_index=1,
            move=("judge", 0),
        ).encode()
        == "%xt%zm%320%1%judge%0%"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_card_jitsu_table_join_start_pick_settle(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1, capability=capability))
    b = memory_session("b", _player(2, capability=capability))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, DOJO_COURT_EXT_ID)
    await engine.rooms.join(b, DOJO_COURT_EXT_ID)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    join_wire = f"%xt%a%jt%{DOJO_INTERNAL}%{CARD_JITSU_TABLE_ID}%"
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(join_wire),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(join_wire),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert a.player is not None and a.player.table_id == CARD_JITSU_TABLE_ID
    assert b.player is not None and b.player.table_id == CARD_JITSU_TABLE_ID
    assert a.player.playing is False
    table = engine.tables.get(CARD_JITSU_TABLE_ID)
    assert table is not None
    assert table.definition.rules_key == MatchRulesKey.CARD_JITSU.value
    assert table.phase is MatchPhase.LOBBY
    # Stay in Dojo Court — table path has no arena transfer.
    assert a.player.room_id == DOJO_INTERNAL
    assert b.player.room_id == DOJO_INTERNAL

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jz%-1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert JoinTableGamePacket(seat_index=0).encode() in a.outbound
    assert UpdateTableGamePacket(seat_index=0, nickname="p1").encode() in a.outbound
    assert UpdateTableGamePacket(seat_index=0, nickname="p1").encode() in b.outbound
    assert a.player.playing is True
    assert table.phase is MatchPhase.READY
    assert table.active_match is None

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jz%-1%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert JoinTableGamePacket(seat_index=1).encode() in b.outbound
    assert StartTableGamePacket(game_name="CardJitsu").encode() in a.outbound
    assert StartTableGamePacket(game_name="CardJitsu").encode() in b.outbound
    assert table.active_match is not None
    assert table.active_match.phase is MatchPhase.ACTIVE
    assert table.phase is MatchPhase.ACTIVE

    a.outbound.clear()
    b.outbound.clear()
    ok_gz = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gz%-1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert ok_gz is True
    assert any(p.startswith("%xt%gz%") for p in a.outbound)

    # Deal fills hand (starter catalog tokens) then three fire wins for seat 0
    # with distinct colors → same-element color-bank win.
    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%deal%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    deal_lines = [line for line in a.outbound if line.startswith("%xt%zm%320%0%deal%")]
    assert deal_lines
    assert deal_lines[0].count("%") >= 8  # room + seat + deal + ≥1 card token
    assert table.active_match is not None
    assert len(table.active_match.state["hands"][0]) == 5

    rounds = (
        ("pick|f|8|r", "pick|s|2|b"),
        ("pick|f|9|b", "pick|s|3|g"),
        ("pick|f|10|g", "pick|s|4|y"),
    )
    for pick_a, pick_b in rounds:
        a.outbound.clear()
        b.outbound.clear()
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet(f"%xt%z%zm%-1%{pick_a}%"),
            HandlerDeps().bind(a, engine),
            session=a,
        )
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet(f"%xt%z%zm%-1%{pick_b}%"),
            HandlerDeps().bind(b, engine),
            session=b,
        )

    assert GameOverPacket(room_id=DOJO_INTERNAL, coins=10).encode() in a.outbound
    assert GameOverPacket(room_id=DOJO_INTERNAL, coins=5).encode() in b.outbound
    assert await engine.economy.balance(1) == 10
    assert await engine.economy.balance(2) == 5
    assert a.player.table_id is None
    assert b.player.table_id is None
    assert a.player.playing is False
    assert table.active_match is None
    assert table.occupied_count == 0
    assert a.player.room_id == DOJO_INTERNAL


@pytest.mark.asyncio
async def test_card_jitsu_mid_match_leave_forfeits() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, DOJO_COURT_EXT_ID)
    await engine.rooms.join(b, DOJO_COURT_EXT_ID)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    join_wire = f"%xt%a%jt%{DOJO_INTERNAL}%{CARD_JITSU_TABLE_ID}%"
    for session in (a, b):
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet(join_wire),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%z%jz%-1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )

    table = engine.tables.get(CARD_JITSU_TABLE_ID)
    assert table is not None and table.active_match is not None

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(f"%xt%a%lt%{DOJO_INTERNAL}%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert CloseTableGamePacket(nickname="p1").encode() in b.outbound
    # Forfeit: leaver scores 0 → 0 coins; winner 100 → 10.
    assert GameOverPacket(room_id=DOJO_INTERNAL, coins=0).encode() in a.outbound
    assert GameOverPacket(room_id=DOJO_INTERNAL, coins=10).encode() in b.outbound
    assert a.player is not None and a.player.table_id is None
    assert b.player is not None and b.player.table_id is None
    assert table.active_match is None
    assert (
        UpdateTablePacket(
            room_id=DOJO_INTERNAL,
            table_id=CARD_JITSU_TABLE_ID,
            player_count=0,
        ).encode()
        in b.outbound
    )


@pytest.mark.asyncio
async def test_card_jitsu_single_jz_does_not_start_until_second() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, DOJO_COURT_EXT_ID)
    await engine.rooms.join(b, DOJO_COURT_EXT_ID)

    await engine.tables.join_table(a, CARD_JITSU_TABLE_ID)
    await engine.tables.join_table(b, CARD_JITSU_TABLE_ID)
    a.outbound.clear()
    result = await engine.tables.join_table_game(a)
    assert not isinstance(result, MatchError)
    assert result.started is False
    assert StartTableGamePacket(game_name="CardJitsu").encode() not in a.outbound
    table = engine.tables.get(CARD_JITSU_TABLE_ID)
    assert table is not None
    assert table.active_match is None


@pytest.mark.asyncio
async def test_card_jitsu_all_dojo_mats_seeded() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    for table_id in DOJO_MAT_TABLE_IDS:
        table = engine.tables.get(table_id)
        assert table is not None
        assert table.definition.room_ext_id == DOJO_COURT_EXT_ID
        assert table.definition.rules_key == MatchRulesKey.CARD_JITSU.value
        assert table.definition.seat_count == 2
