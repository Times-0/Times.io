"""Paint By Letters score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.paint_by_letters import (
    PAINT_BY_LETTERS,
    PAINT_BY_LETTERS_BOOK2,
    PAINT_BY_LETTERS_BOOK3,
    PAINT_BY_LETTERS_BOOK_SPECS,
    PAINT_BY_LETTERS_RULES,
    PAINT_BY_LETTERS_STAMP_GROUP_ID,
    PaintByLettersRules,
    PaintByLettersRunSummary,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    JoinAction,
    MatchFailureKind,
    PaintByLettersBook,
    SoloGameRulesKey,
    WaddleAction,
    XtCategory,
)
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import DualXtPacket, GameOverPacket
from timesio.protocol.router import HandlerDeps


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_definitions_bind_shared_rules_key_and_raw_score() -> None:
    for definition, book, room in (
        (PAINT_BY_LETTERS, PaintByLettersBook.MY_PUFFLE, 917),
        (PAINT_BY_LETTERS_BOOK2, PaintByLettersBook.BURNT_OUT_BULBS, 918),
        (PAINT_BY_LETTERS_BOOK3, PaintByLettersBook.LIME_GREEN_DOJO_CLEAN, 919),
    ):
        assert definition.room_ext_id == room
        assert definition.rules_key == SoloGameRulesKey.PAINT_BY_LETTERS.value
        assert definition.score_mode.value == "raw_score"
        assert definition.stamp_ids == ()
        assert definition.max_coins == PAINT_BY_LETTERS_BOOK_SPECS[book].max_coins
    assert PAINT_BY_LETTERS_RULES.stamp_group_id == PAINT_BY_LETTERS_STAMP_GROUP_ID


def test_wiki_coin_tables_and_lime_green_cap() -> None:
    my_puffle = PaintByLettersRules(book=PaintByLettersBook.MY_PUFFLE)
    assert my_puffle.wiki_coins_for_run(
        PaintByLettersRunSummary(
            book=PaintByLettersBook.MY_PUFFLE,
            completed=True,
            bonus_coins_found=5,
        )
    ) == 250
    assert my_puffle.wiki_coins_for_run(
        PaintByLettersRunSummary(
            book=PaintByLettersBook.MY_PUFFLE,
            completed=False,
            bonus_coins_found=3,
        )
    ) == 60  # quit early → bonus only

    bulbs = PaintByLettersRules(book=PaintByLettersBook.BURNT_OUT_BULBS)
    assert bulbs.wiki_coins_for_run(
        PaintByLettersRunSummary(
            book=PaintByLettersBook.BURNT_OUT_BULBS,
            completed=True,
            bonus_coins_found=7,
        )
    ) == 800

    lime = PaintByLettersRules(book=PaintByLettersBook.LIME_GREEN_DOJO_CLEAN)
    # Raw 160 + 8×60 + 300 = 940; wiki / client end-screen caps at 800.
    assert lime.wiki_coins_for_run(
        PaintByLettersRunSummary(
            book=PaintByLettersBook.LIME_GREEN_DOJO_CLEAN,
            completed=True,
            bonus_coins_found=8,
        )
    ) == 800
    assert lime.client_score_for_run(
        PaintByLettersRunSummary(
            book=PaintByLettersBook.LIME_GREEN_DOJO_CLEAN,
            completed=True,
            bonus_coins_found=8,
        )
    ) == 800


def test_partial_complete_without_all_found_bonus() -> None:
    rules = PaintByLettersRules(book=PaintByLettersBook.MY_PUFFLE)
    coins = rules.wiki_coins_for_run(
        PaintByLettersRunSummary(
            book=PaintByLettersBook.MY_PUFFLE,
            completed=True,
            bonus_coins_found=2,
        )
    )
    assert coins == 50 + 2 * 20


def test_settle_raw_empty_stamp_group_no_double() -> None:
    settle = PAINT_BY_LETTERS_RULES.settle(90)
    assert settle.coins == 90
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 0, 0)


def test_settle_all_stamps_doubles_coins_when_catalog_bound() -> None:
    rules = PaintByLettersRules(
        book=PaintByLettersBook.MY_PUFFLE,
        stamp_ids=(7001, 7002),
    )
    settle = rules.settle(
        100,
        owned_stamp_ids=(7001, 7002, 99),
        recent_stamp_ids=(7002,),
        total_stamps=3,
    )
    assert settle.coins == 200
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "7002"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_book_max() -> None:
    with pytest.raises(MatchError) as exc:
        PAINT_BY_LETTERS_RULES.coins_for_score(251)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("room_ext_id", "score", "coins"),
    [
        (917, 90, 90),
        (918, 220, 220),
        (919, 160, 160),
    ],
)
async def test_session_score_emits_stamp_end_screen(
    room_ext_id: int,
    score: int,
    coins: int,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, room_ext_id)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.PAINT_BY_LETTERS.value

    session.outbound.clear()
    scored = await engine.games.score(session, score)
    assert not isinstance(scored, MatchError)
    assert scored.coins == coins
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=room_ext_id,
            coins=coins,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=7001, category_id=0, name="PBL Remake A"),
            StampCatalogEntry(id=7002, category_id=0, name="PBL Remake B"),
        )
    )
    await stamps.earn(1, 7001)
    await stamps.earn(1, 7002)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(
        PAINT_BY_LETTERS.model_copy(update={"stamp_ids": (7001, 7002)})
    )
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 917)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 200
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=917,
            coins=200,
            recent_stamp_ids="7001|7002",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
@pytest.mark.parametrize(
    ("room_ext_id", "score", "coins"),
    [
        (917, 50, 50),
        (918, 220, 220),
        (919, 160, 160),
    ],
)
async def test_paint_by_letters_xt_join_score_leave_stamp_zo(
    capability: Capability,
    room_ext_id: int,
    score: int,
    coins: int,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(room_ext_id,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(room_ext_id)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(score,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=room_ext_id,
        coins=coins,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=0,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == f"%xt%zo%{room_ext_id}%{coins}%%0%0%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == coins

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.LEAVE_GAME,
                room_id=-1,
                args=(),
            ).encode()
        ),
        deps,
    )
    assert session.player.playing is False
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(100)


def test_game_over_packet_stamp_form_for_paint_by_letters() -> None:
    assert (
        GameOverPacket(
            room_id=917,
            coins=250,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
        == "%xt%zo%917%250%%0%0%0%"
    )
