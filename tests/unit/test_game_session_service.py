"""Solo mini-game session service — enter / score / leave."""

from __future__ import annotations

import pytest

from timesio.domain.economy import MemoryEconomyStore
from timesio.domain.game_session import GameSessionService, ScoreCreditMode
from timesio.domain.games import (
    AQUA_GRABBER,
    BEAN_COUNTERS,
    BITS_AND_BOLTS,
    CART_SURFER,
    CATCHIN_WAVES,
    DANCE_CONTEST,
    DJ3K,
    HYDRO_HOPPER,
    ICE_FISHING,
    JET_PACK,
    PAINT_BY_LETTERS,
    PAINT_BY_LETTERS_BOOK2,
    PAINT_BY_LETTERS_BOOK3,
    PIZZATRON,
    PUFFLE_LAUNCH,
    PUFFLE_ROUNDUP,
    PUFFLESCAPE,
    SMOOTHIE_SMASH,
    SYSTEM_DEFENDER_ARCADE,
    THIN_ICE,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import MatchFailureKind, RoomKind
from timesio.errors import MatchError


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_seed_registers_builtin_arcade_rooms() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    assert engine.games.get(905) == CART_SURFER
    assert engine.games.get(904) == ICE_FISHING
    assert engine.games.get(901) == BEAN_COUNTERS
    assert engine.games.get(902) == PUFFLE_ROUNDUP
    assert engine.games.get(903) == HYDRO_HOPPER
    assert engine.games.get(906) == JET_PACK
    assert engine.games.get(909) == THIN_ICE
    assert engine.games.get(910) == PIZZATRON
    assert engine.games.get(912) == CATCHIN_WAVES
    assert engine.games.get(916) == AQUA_GRABBER
    assert engine.games.get(917) == PAINT_BY_LETTERS
    assert engine.games.get(918) == PAINT_BY_LETTERS_BOOK2
    assert engine.games.get(919) == PAINT_BY_LETTERS_BOOK3
    assert engine.games.get(926) == DJ3K
    assert engine.games.get(955) == PUFFLE_LAUNCH
    assert engine.games.get(959) == SMOOTHIE_SMASH
    assert engine.games.get(956) == BITS_AND_BOLTS
    assert engine.games.get(957) == PUFFLESCAPE
    assert engine.games.get(952) == DANCE_CONTEST
    assert engine.games.get(950) == SYSTEM_DEFENDER_ARCADE
    # Stub match arena keeps room 900 as MATCH_ARENA; Astro Barrier stays
    # unregistered so j#jg cannot dual-bind onto the arena place.
    assert engine.games.get(900) is None
    match_room = engine.rooms.get_by_ext(900)
    assert match_room is not None and match_room.kind is RoomKind.MATCH_ARENA
    for ext_id in (
        901,
        902,
        903,
        904,
        905,
        906,
        909,
        910,
        912,
        916,
        917,
        918,
        919,
        926,
        950,
        952,
        955,
        956,
        957,
        959,
    ):
        room = engine.rooms.get_by_ext(ext_id)
        assert room is not None and room.kind is RoomKind.ARCADE


@pytest.mark.asyncio
async def test_enter_score_leave_cart_surfer_divide_by_ten() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    store = engine.economy.store if engine.economy is not None else None
    assert isinstance(store, MemoryEconomyStore)

    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, 905)
    assert not isinstance(entered, MatchError)
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(905)
    assert entered.session.return_ext_id == 100
    assert entered.session.definition == CART_SURFER

    session.outbound.clear()
    scored = await engine.games.score(session, 80)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 8  # Timeline round(score/10)
    assert await engine.economy.balance(1) == 8  # type: ignore[union-attr]
    assert scored.packet.encode() == "%xt%zo%905%8%%0%12%0%"

    left = await engine.games.leave(session, restore_room=True)
    assert left.session is not None
    assert session.player.playing is False
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(100)
    assert engine.games.session_of(1) is None


@pytest.mark.asyncio
async def test_bean_counters_divide_by_ten_coins() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, 901)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition == BEAN_COUNTERS

    session.outbound.clear()
    scored = await engine.games.score(session, 55)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 6  # round(55 / 10)
    assert await engine.economy.balance(1) == 6  # type: ignore[union-attr]
    assert scored.packet.encode() == "%xt%zo%901%6%%0%0%0%"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("ext_id", "score", "coins"),
    [
        (902, 100, 10),  # Puffle Round-Up
        (903, 29, 3),  # Hydro-Hopper — round(29 / 10)
        (909, 55, 6),  # Thin Ice — round(55 / 10)
        (926, 47, 5),  # DJ3K — round(47 / 10)
        (955, 80, 8),  # Puffle Launch
        (959, 35, 4),  # Smoothie Smash — round(35 / 10)
        (956, 60, 6),  # Bits & Bolts
        (957, 25, 2),  # Pufflescape — round(25 / 10)
    ],
)
async def test_pack_titles_divide_by_ten(
    ext_id: int,
    score: int,
    coins: int,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 110)
    await engine.games.enter(session, ext_id)
    scored = await engine.games.score(session, score)
    assert not isinstance(scored, MatchError)
    assert scored.coins == coins


@pytest.mark.asyncio
async def test_jet_pack_divide_by_ten_stamp_settle() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, 906)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition == JET_PACK
    assert entered.session.definition.score_mode.value == "divide_by_ten"
    assert entered.session.definition.rules_key == "jet_pack"

    session.outbound.clear()
    scored = await engine.games.score(session, 75)
    assert not isinstance(scored, MatchError)
    # Timeline primary ÷10 (Houdini RAW for 906 is not followed).
    assert scored.coins == 8
    assert scored.packet.encode() == "%xt%zo%906%8%%0%18%0%"
    assert await engine.economy.balance(1) == 8  # type: ignore[union-attr]


@pytest.mark.asyncio
async def test_pizzatron_divide_by_ten_stamp_settle() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, 910)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition == PIZZATRON
    assert entered.session.definition.score_mode.value == "divide_by_ten"
    assert entered.session.definition.rules_key == "pizzatron"

    session.outbound.clear()
    scored = await engine.games.score(session, 120)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 12
    assert scored.packet.encode() == "%xt%zo%910%12%%0%10%0%"
    assert await engine.economy.balance(1) == 12  # type: ignore[union-attr]


@pytest.mark.asyncio
async def test_catchin_waves_divide_by_ten_stamp_settle() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, 912)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition == CATCHIN_WAVES
    assert entered.session.definition.score_mode.value == "divide_by_ten"
    assert entered.session.definition.rules_key == "catchin_waves"

    session.outbound.clear()
    scored = await engine.games.score(session, 88)
    assert not isinstance(scored, MatchError)
    # Timeline primary ÷10 (Houdini RAW for 912 is not followed).
    assert scored.coins == 9
    assert scored.packet.encode() == "%xt%zo%912%9%%0%22%0%"
    assert await engine.economy.balance(1) == 9  # type: ignore[union-attr]


@pytest.mark.asyncio
async def test_aqua_grabber_divide_by_ten_stamp_settle() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, 916)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition == AQUA_GRABBER
    assert entered.session.definition.score_mode.value == "divide_by_ten"
    assert entered.session.definition.rules_key == "aqua_grabber"

    session.outbound.clear()
    scored = await engine.games.score(session, 4500)  # grand pearl 300 × 10
    assert not isinstance(scored, MatchError)
    # Timeline primary ÷10 (Houdini RAW for 916 is not followed).
    assert scored.coins == 450
    assert scored.packet.encode() == "%xt%zo%916%450%%0%20%0%"
    assert await engine.economy.balance(1) == 450  # type: ignore[union-attr]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("ext_id", "definition", "score", "coins"),
    [
        (917, PAINT_BY_LETTERS, 90, 90),
        (918, PAINT_BY_LETTERS_BOOK2, 55, 55),
        (919, PAINT_BY_LETTERS_BOOK3, 61, 61),
    ],
)
async def test_paint_by_letters_raw_rules_stamp_zo(
    ext_id: int,
    definition: object,
    score: int,
    coins: int,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, ext_id)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition == definition
    assert entered.session.definition.score_mode.value == "raw_score"
    assert entered.session.definition.rules_key == "paint_by_letters"

    session.outbound.clear()
    scored = await engine.games.score(session, score)
    assert not isinstance(scored, MatchError)
    assert scored.coins == coins
    assert scored.packet.encode() == f"%xt%zo%{ext_id}%{coins}%%0%0%0%"
    assert await engine.economy.balance(1) == coins  # type: ignore[union-attr]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("ext_id", "definition", "score", "coins"),
    [
        (952, DANCE_CONTEST, 70, 70),
        (950, SYSTEM_DEFENDER_ARCADE, 45, 45),
    ],
)
async def test_dance_defender_raw_score_coins(
    ext_id: int,
    definition: object,
    score: int,
    coins: int,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, ext_id)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition == definition

    scored = await engine.games.score(session, score)
    assert not isinstance(scored, MatchError)
    assert scored.coins == coins
    assert await engine.economy.balance(1) == coins  # type: ignore[union-attr]


@pytest.mark.asyncio
async def test_ice_fishing_score_rejected_over_cap() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 904)

    # Rules path: soft client-score ceiling (Timeline ÷10 settle).
    err = await engine.games.score(session, 500_001)
    assert isinstance(err, MatchError)
    assert err.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_divide_by_ten_mode() -> None:
    from timesio.domain.game_session import MiniGameDefinition
    from timesio.domain.room import RoomService

    games = GameSessionService(RoomService(), seed_builtin=False)
    games.register(
        MiniGameDefinition(
            key="astro",
            name="Astro Barrier",
            room_ext_id=990,
            score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
        )
    )
    definition = games.get(990)
    assert definition is not None
    assert games.coins_for_score(definition, 55) == 6


@pytest.mark.asyncio
async def test_unknown_game_and_busy() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    err = await engine.games.enter(session, 9999)
    assert isinstance(err, MatchError)
    assert err.kind is MatchFailureKind.WRONG_ROOM

    session.player.playing = True  # type: ignore[union-attr]
    busy = await engine.games.enter(session, 905)
    assert isinstance(busy, MatchError)
    assert busy.kind is MatchFailureKind.BUSY
