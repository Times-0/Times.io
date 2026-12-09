"""Puffle XT handlers: walk / care / list / adopt / interact + edge cases."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.puffle import (
    ADOPT_COST,
    FEED_COST,
    MemoryPuffleStore,
    OwnedPuffle,
    PuffleCareMeters,
    PuffleService,
    apply_care,
)
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    ConnectionPhase,
    PuffleAction,
    PuffleCareKind,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.adapters.puffle import (
    care_puffle_string,
    my_puffles_string,
    player_puffles_string,
    walk_ack_string,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    AdoptPuffleBody,
    GetPlayerPufflesBody,
    WalkPuffleBody,
    build_world_router,
    puffle_router,
)
from timesio.protocol.packets import (
    AdoptPufflePacket,
    BathPufflePacket,
    FeedPufflePacket,
    GetMyPufflesPacket,
    GetPlayerPufflesPacket,
    PlayPufflePacket,
    WalkPufflePacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _owned(
    *,
    puffle_id: int,
    penguin_id: int,
    puffle_type_id: int = 1,
    walked: bool = False,
    health: int = 100,
    hunger: int = 100,
    rest: int = 100,
    name: str | None = None,
) -> OwnedPuffle:
    return OwnedPuffle(
        puffle_id=puffle_id,
        penguin_id=penguin_id,
        puffle_type_id=puffle_type_id,
        name=name or f"p{puffle_id}",
        care=PuffleCareMeters(health=health, hunger=hunger, rest=rest),
        walked=walked,
        adopted_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


def test_puffle_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.WALK) == "p#pw"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.GET_MY_PUFFLES) == "p#pgu"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.FEED) == "p#pf"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.INTERACTION_REST) == "p#ir"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.GET_MY_PUFFLE_STATS) == "p#pgmps"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.CHECK_PUFFLE_NAME) == "p#checkpufflename"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.PUFFLE_TRICK) == "p#puffletrick"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.PUFFLE_DIG) == "p#puffledig"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.GET_DIG_COOLDOWN) == "p#getdigcooldown"
    assert xt_action_key(XtCategory.PUFFLE, PuffleAction.PUFFLE_SWAP) == "p#puffleswap"
    assert (
        xt_action_key(XtCategory.PUFFLE, PuffleAction.CARE_STATION_MENU)
        == "p#carestationmenu"
    )

    pkt = decode_packet("%xt%p%pw%100%7%1%")
    body = body_from_packet(WalkPuffleBody, pkt)
    assert isinstance(body, WalkPuffleBody)
    assert body.puffle_id == 7
    assert body.walking == 1

    pg = decode_packet("%xt%p%pg%100%42%")
    pg_body = body_from_packet(GetPlayerPufflesBody, pg)
    assert pg_body.penguin_id == 42

    pn = decode_packet("%xt%p%pn%100%3%Blue%")
    adopt = body_from_packet(AdoptPuffleBody, pn)
    assert adopt.puffle_type_id == 3
    assert adopt.name == "Blue"


def test_puffle_packets_and_adapters_encode() -> None:
    row = _owned(puffle_id=9, penguin_id=1, puffle_type_id=2, name="Fluffy", walked=True)
    assert care_puffle_string(row) == "9|Fluffy|2|100|100|100"
    assert my_puffles_string([row]) == "9|Fluffy|2|100|100|100|100|100|100"
    assert player_puffles_string([row]) == "9|Fluffy|2|100|100|100|100|100|100|0|0|1"
    assert walk_ack_string(9, walked=True).endswith("|1")
    assert walk_ack_string(9, walked=True).count("|") == 12

    assert (
        GetMyPufflesPacket(puffles="a%b", room_id=5).encode() == "%xt%pgu%5%a%b%"
    )
    assert (
        GetPlayerPufflesPacket(puffles="x", room_id=1).encode() == "%xt%pg%1%x%"
    )
    assert (
        WalkPufflePacket(room_id=1, penguin_id=7, puffle="9|||||||||||1").encode()
        == "%xt%pw%1%7%9|||||||||||1%"
    )
    assert (
        FeedPufflePacket(coins=90, puffle="9|Fluffy|2|100|100|100").encode()
        == "%xt%pf%-1%90%9|Fluffy|2|100|100|100%"
    )
    assert (
        PlayPufflePacket(puffle="9|n|1|80|70|60", play_type=1).encode()
        == "%xt%pp%-1%9|n|1|80|70|60%1%"
    )
    assert (
        BathPufflePacket(coins=5, puffle="1|a|0|100|100|100").encode()
        == "%xt%pb%-1%5%1|a|0|100|100|100%"
    )
    assert (
        AdoptPufflePacket(coins=200, puffle="1|Blue|3|100|100|100").encode()
        == "%xt%pn%-1%200%1|Blue|3|100|100|100%"
    )


def test_apply_care_deterministic_and_clamped() -> None:
    meters = PuffleCareMeters(health=95, hunger=95, rest=95)
    fed, cost, play = apply_care(meters, PuffleCareKind.FEED)
    assert cost == FEED_COST
    assert play == 0
    assert fed.hunger == 100
    assert fed.health == 100

    low = PuffleCareMeters(5, 5, 5)
    played, play_cost, play_type = apply_care(low, PuffleCareKind.PLAY)
    assert play_cost == 0
    assert play_type == 0
    assert played.hunger == 0
    assert played.rest == 0


@pytest.mark.asyncio
async def test_get_my_and_player_puffles_handlers() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={
            7: [
                _owned(puffle_id=1, penguin_id=7, puffle_type_id=1, name="A"),
                _owned(puffle_id=2, penguin_id=7, puffle_type_id=2, name="B", walked=True),
            ]
        }
    )
    engine = WorldEngine(world_id="1", capacity=50)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)

    player = _player(7)
    session = memory_session("s7", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pgu%100%"),
        deps,
        session=session,
    )
    assert ok is True
    assert any(line.startswith("%xt%pgu%") for line in session.outbound)
    assert "1|A|1|" in session.outbound[-1]

    visitor = _player(9)
    visitor_session = memory_session("s9", visitor)
    await engine.attach_session(visitor_session, visitor)
    await engine.rooms.join(visitor_session, 100)
    deps_v = HandlerDeps().bind(visitor_session, engine)
    ok_pg = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pg%100%7%"),
        deps_v,
        session=visitor_session,
    )
    assert ok_pg is True
    assert visitor_session.outbound[-1].startswith("%xt%pg%")
    assert visitor_session.outbound[-1].endswith("|0|0|1%")


@pytest.mark.asyncio
async def test_walk_handler_sets_and_clears() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={3: [_owned(puffle_id=11, penguin_id=3, puffle_type_id=4)]}
    )
    engine = WorldEngine(world_id="1", capacity=50)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)
    player = _player(3)
    session = memory_session("sw", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)

    peer = _player(4)
    peer_session = memory_session("sp", peer)
    await engine.attach_session(peer_session, peer)
    await engine.rooms.join(peer_session, 100)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pw%100%11%1%"),
        deps,
        session=session,
    )
    assert ok is True
    assert player.walking_puffle_id == 11
    assert player.walking_puffle_type == 4
    assert any(line.startswith("%xt%pw%") for line in peer_session.outbound)

    ok_stop = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pw%100%11%0%"),
        deps,
        session=session,
    )
    assert ok_stop is True
    assert player.walking_puffle_id == 0
    assert player.walking_puffle_type == 0


@pytest.mark.asyncio
async def test_walk_unknown_puffle_is_noop() -> None:
    store = MemoryPuffleStore(puffles_by_penguin={3: []})
    engine = WorldEngine(world_id="1", capacity=50)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)
    player = _player(3)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    before = list(session.outbound)

    router = build_world_router()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pw%100%99%1%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
    assert session.outbound == before


@pytest.mark.asyncio
async def test_feed_and_insufficient_funds() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={
            5: [_owned(puffle_id=1, penguin_id=5, hunger=50, health=50, rest=50)]
        }
    )
    economy = EconomyService(store=MemoryEconomyStore(balances={5: FEED_COST - 1}))
    engine = WorldEngine(world_id="1", capacity=50, economy=economy)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)
    player = _player(5)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pf%100%1%"),
        deps,
        session=session,
    )
    assert ok is True
    assert any("%xt%e%" in line and "401" in line for line in session.outbound)
    owned = await store.get_owned(5, 1)
    assert owned is not None
    assert owned.care.hunger == 50  # unchanged when funds fail

    economy.store.balances[5] = 100
    session.outbound.clear()
    ok2 = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pf%100%1%"),
        deps,
        session=session,
    )
    assert ok2 is True
    assert any(line.startswith("%xt%pf%") for line in session.outbound)
    owned2 = await store.get_owned(5, 1)
    assert owned2 is not None
    assert owned2.care.hunger == 65
    assert await economy.balance(5) == 100 - FEED_COST


@pytest.mark.asyncio
async def test_play_rest_treat_bath_handlers() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={
            8: [_owned(puffle_id=2, penguin_id=8, hunger=80, health=80, rest=90)]
        }
    )
    economy = EconomyService(store=MemoryEconomyStore(balances={8: 50}))
    engine = WorldEngine(world_id="1", capacity=50, economy=economy)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)
    player = _player(8)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%p%pp%100%2%"), deps, session=session
    )
    assert any(line.startswith("%xt%pp%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%p%pr%100%2%"), deps, session=session
    )
    assert any(line.startswith("%xt%pr%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%p%pt%100%2%3%"), deps, session=session
    )
    assert any(line.startswith("%xt%pt%") and "%3%" in line for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%p%pb%100%2%"), deps, session=session
    )
    assert any(line.startswith("%xt%pb%") for line in session.outbound)


@pytest.mark.asyncio
async def test_adopt_handler_debits_and_acks() -> None:
    store = MemoryPuffleStore()
    economy = EconomyService(store=MemoryEconomyStore(balances={2: ADOPT_COST + 25}))
    engine = WorldEngine(world_id="1", capacity=50, economy=economy)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)
    player = _player(2)
    session = memory_session("s", player)
    await engine.attach_session(session, player)

    router = build_world_router()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pn%100%4%Snowy%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
    assert any(line.startswith("%xt%pn%") for line in session.outbound)
    rows = await store.list_owned(2)
    assert len(rows) == 1
    assert rows[0].name == "Snowy"
    assert rows[0].puffle_type_id == 4
    assert await economy.balance(2) == 25


@pytest.mark.asyncio
async def test_adopt_insufficient_funds() -> None:
    store = MemoryPuffleStore()
    economy = EconomyService(store=MemoryEconomyStore(balances={2: 10}))
    engine = WorldEngine(world_id="1", capacity=50, economy=economy)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)
    player = _player(2)
    session = memory_session("s", player)
    await engine.attach_session(session, player)

    ok = await build_world_router().dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pn%100%1%X%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
    assert any("401" in line for line in session.outbound)
    assert await store.list_owned(2) == []


@pytest.mark.asyncio
async def test_move_frame_and_interactions() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={1: [_owned(puffle_id=5, penguin_id=1, hunger=40, rest=40)]}
    )
    economy = EconomyService(store=MemoryEconomyStore(balances={1: 100}))
    engine = WorldEngine(world_id="1", capacity=50, economy=economy)
    engine.puffles = PuffleService(rooms=engine.rooms, store=store)
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pm%100%5%10%20%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%pm%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%ps%100%5%12%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%ps%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pip%100%5%1%2%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%pip%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pir%100%5%3%4%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%pir%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%ip%100%5%5%6%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%ip%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%ir%100%5%7%8%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%ir%") for line in session.outbound)

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%if%100%5%9%10%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%if%") for line in session.outbound)


@pytest.mark.asyncio
async def test_care_ux_stats_items_name_handler_trick() -> None:
    """Remaining AS3 care UX after #19: pgmps/pgpi/papi/pcid/name/phg/phs/trick."""
    from timesio.domain.puffle import MemoryCareItemStore
    from timesio.enums import Capability

    store = MemoryPuffleStore(
        puffles_by_penguin={
            11: [
                _owned(
                    puffle_id=3,
                    penguin_id=11,
                    hunger=50,
                    health=50,
                    rest=50,
                    name="Pip",
                )
            ]
        }
    )
    care_store = MemoryCareItemStore()
    economy = EconomyService(store=MemoryEconomyStore(balances={11: 100}))
    engine = WorldEngine(world_id="1", capacity=50, economy=economy)
    engine.puffles = PuffleService(
        rooms=engine.rooms,
        store=store,
        care_items=care_store,
    )

    player = _player(11, capability=Capability.AS3)
    session = memory_session("s11", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)

    peer = _player(12, capability=Capability.AS2)
    peer_session = memory_session("s12", peer)
    await engine.attach_session(peer_session, peer)
    await engine.rooms.join(peer_session, 100)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    for key in (
        "p#pgmps",
        "p#pgpi",
        "p#papi",
        "p#pcid",
        "p#checkpufflename",
        "p#pcn",
        "p#phg",
        "p#phs",
        "p#puffletrick",
    ):
        assert key in keys

    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pgmps%100%"),
        deps,
        session=session,
    )
    assert any(
        line.startswith("%xt%pgmps%") and "3|50|50|50|50" in line
        for line in session.outbound
    )
    assert any(line.startswith("%xt%pgmps%") for line in peer_session.outbound)

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%papi%100%1%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%papi%") for line in session.outbound)
    assert await economy.balance(11) == 100 - FEED_COST
    assert (await care_store.quantity(11, 1)) == 1

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pgpi%100%"),
        deps,
        session=session,
    )
    assert session.outbound[-1].startswith("%xt%pgpi%")
    assert "1|1" in session.outbound[-1]

    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pcid%100%3%1%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%pcid%") for line in session.outbound)
    assert any(line.startswith("%xt%pcid%") for line in peer_session.outbound)
    owned = await store.get_owned(11, 3)
    assert owned is not None
    assert owned.care.hunger == 65
    assert (await care_store.quantity(11, 1)) == 0

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%checkpufflename%100%Fluffy%"),
        deps,
        session=session,
    )
    assert session.outbound[-1] == "%xt%checkpufflename%100%Fluffy%1%"

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pcn%100%bad name!%"),
        deps,
        session=session,
    )
    assert session.outbound[-1].endswith("%0%")

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%phg%100%"),
        deps,
        session=session,
    )
    assert session.outbound[-1] == "%xt%phg%100%0%"
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%phs%100%"),
        deps,
        session=session,
    )
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%phg%100%"),
        deps,
        session=session,
    )
    assert session.outbound[-1] == "%xt%phg%100%1%"

    # Trick requires a walking puffle.
    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%puffletrick%100%4%"),
        deps,
        session=session,
    )
    assert not any(line.startswith("%xt%puffletrick%") for line in session.outbound)

    await engine.puffles.set_walking(player, 3)
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%puffletrick%100%4%"),
        deps,
        session=session,
    )
    assert any(
        line == "%xt%puffletrick%100%11%4%" for line in session.outbound + peer_session.outbound
    )


@pytest.mark.asyncio
async def test_dig_gold_backyard_care_station_handlers() -> None:
    """Deferred dig / gold / backyard / care-station surfaces after #39."""
    from timesio.domain.puffle import (
        GOLD_OBERRY_ITEM_ID,
        GOLD_PUFFLE_NUGGET_THRESHOLD,
        MemoryCareItemStore,
    )
    from timesio.enums import Capability

    store = MemoryPuffleStore(
        puffles_by_penguin={
            21: [
                _owned(puffle_id=5, penguin_id=21, walked=True, name="Dig"),
                _owned(puffle_id=6, penguin_id=21, walked=False, name="Park"),
            ]
        }
    )
    care_store = MemoryCareItemStore()
    await care_store.add(21, 37, 1)
    economy = EconomyService(store=MemoryEconomyStore(balances={21: 50}))
    engine = WorldEngine(world_id="1", capacity=50, economy=economy)
    engine.puffles = PuffleService(
        rooms=engine.rooms,
        store=store,
        care_items=care_store,
    )

    player = _player(21, capability=Capability.AS3)
    session = memory_session("s21", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)
    await engine.puffles.hydrate_player(player)

    peer = _player(22, capability=Capability.AS2)
    peer_session = memory_session("s22", peer)
    await engine.attach_session(peer_session, peer)
    await engine.rooms.join(peer_session, 100)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    for key in (
        "p#getdigcooldown",
        "p#puffledig",
        "p#puffledigoncommand",
        "p#revealgoldpuffle",
        "p#puffleswap",
        "p#pufflewalkswap",
        "p#prp",
        "p#puphi",
        "p#carestationmenu",
        "p#carestationmenuchoice",
    ):
        assert key in {k for (_phase, k) in router._handlers}  # noqa: SLF001

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%getdigcooldown%100%"),
        deps,
        session=session,
    )
    assert session.outbound[-1] == "%xt%getdigcooldown%100%0%"

    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%puffledigoncommand%100%"),
        deps,
        session=session,
    )
    combined = session.outbound + peer_session.outbound
    dig_lines = [line for line in combined if line.startswith("%xt%puffledig%")]
    assert dig_lines
    assert await economy.balance(21) > 50

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%getdigcooldown%100%"),
        deps,
        session=session,
    )
    assert session.outbound[-1].startswith("%xt%getdigcooldown%100%")
    assert not session.outbound[-1].endswith("%0%")

    # Gold path: O'Berry → nuggets → reveal.
    await engine.puffles.deliver_care_item(21, 5, GOLD_OBERRY_ITEM_ID)
    engine.puffles.nuggets[21] = GOLD_PUFFLE_NUGGET_THRESHOLD
    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%revealgoldpuffle%100%"),
        deps,
        session=session,
    )
    assert any(
        line == "%xt%revealgoldpuffle%100%21%"
        for line in session.outbound + peer_session.outbound
    )

    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%puffleswap%100%6%backyard%"),
        deps,
        session=session,
    )
    assert any(
        line == "%xt%puffleswap%100%6%backyard%"
        for line in session.outbound + peer_session.outbound
    )
    parked = await store.get_owned(21, 6)
    assert parked is not None and parked.backyard is True

    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pufflewalkswap%100%6%"),
        deps,
        session=session,
    )
    assert any(line.startswith("%xt%pufflewalkswap%100%21%6%") for line in session.outbound)
    assert player.walking_puffle_id == 6

    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%puphi%100%6%37%"),
        deps,
        session=session,
    )
    assert any(line == "%xt%puphi%100%6%37%" for line in session.outbound + peer_session.outbound)
    hatted = await store.get_owned(21, 6)
    assert hatted is not None and hatted.hat == 37

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%carestationmenu%100%"),
        deps,
        session=session,
    )
    assert session.outbound[-1] == "%xt%carestationmenu%100%1|2%3%"

    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%carestationmenuchoice%100%1%"),
        deps,
        session=session,
    )
    assert any(
        line == "%xt%carestationmenuchoice%100%21%1%"
        for line in session.outbound + peer_session.outbound
    )

    peer_session.outbound.clear()
    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%prp%100%6%"),
        deps,
        session=session,
    )
    assert any(line == "%xt%prp%100%6%" for line in session.outbound + peer_session.outbound)
    assert await store.get_owned(21, 6) is None
    assert player.walking_puffle_id == 0


@pytest.mark.asyncio
async def test_puffle_router_mounted_on_world() -> None:
    assert puffle_router.prefix == XtCategory.PUFFLE
    world = build_world_router()
    # Dispatch unknown owner silently: registered action resolves.
    engine = WorldEngine(world_id="1", capacity=10)
    session = memory_session("s", _player(1))
    await engine.attach_session(session, _player(1))
    ok = await world.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%p%pgu%-1%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
