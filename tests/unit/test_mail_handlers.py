"""Mail / postcard XT handlers: ``l#mst`` / ``mg`` / ``ms`` / ``mc`` / ``md`` / ``mdp``."""

from __future__ import annotations

import pytest

from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.mail import (
    DEFAULT_POSTCARD_COST,
    MailService,
    MemoryMailStore,
    PostcardCatalogEntry,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    CoinLedgerReason,
    ConnectionPhase,
    MailAction,
    MailSendStatus,
    XtCategory,
    xt_action_key,
)
from timesio.errors import WireError
from timesio.protocol.adapters.mail import mail_row_token, mail_sent_timestamp
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    DeleteMailBody,
    DeleteMailFromPlayerBody,
    SendMailBody,
    build_world_router,
    mail_router,
)
from timesio.protocol.packets import (
    DeleteMailFromPlayerPacket,
    GetMailPacket,
    MailReceivedPacket,
    SendMailPacket,
    StartMailPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


def _engine(*, coins: int = 500) -> WorldEngine:
    mail = MailService(store=MemoryMailStore())
    mail.bind_catalog(
        {
            1: PostcardCatalogEntry(id=1, name="Hello", cost=DEFAULT_POSTCARD_COST),
            32: PostcardCatalogEntry(id=32, name="Free", cost=0),
        }
    )
    economy = EconomyService(store=MemoryEconomyStore(balances={1: coins, 2: coins, 3: coins}))
    return WorldEngine(world_id="1", capacity=50, mail=mail, economy=economy)


def test_mail_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.MAIL, MailAction.START_MAIL) == "l#mst"
    assert xt_action_key(XtCategory.MAIL, MailAction.GET_MAIL) == "l#mg"
    assert xt_action_key(XtCategory.MAIL, MailAction.SEND_MAIL) == "l#ms"
    assert xt_action_key(XtCategory.MAIL, MailAction.MAIL_CHECKED) == "l#mc"
    assert xt_action_key(XtCategory.MAIL, MailAction.DELETE_MAIL) == "l#md"
    assert xt_action_key(XtCategory.MAIL, MailAction.DELETE_MAIL_FROM_PLAYER) == "l#mdp"

    send = body_from_packet(SendMailBody, decode_packet("%xt%l%ms%-1%2%1%"))
    assert isinstance(send, SendMailBody)
    assert send.recipient_id == 2
    assert send.postcard_type_id == 1

    delete = body_from_packet(DeleteMailBody, decode_packet("%xt%l%md%-1%9%"))
    assert isinstance(delete, DeleteMailBody)
    assert delete.mail_id == 9

    from_player = body_from_packet(
        DeleteMailFromPlayerBody,
        decode_packet("%xt%l%mdp%-1%0%"),
    )
    assert isinstance(from_player, DeleteMailFromPlayerBody)
    assert from_player.sender_id == 0


def test_mail_packets_encode() -> None:
    assert StartMailPacket(unread=1, total=3, room_id=5).encode() == "%xt%mst%5%1%3%"
    assert GetMailPacket(rows=(), room_id=-1).encode() == "%xt%mg%-1%"
    assert (
        SendMailPacket(coins=40, status=MailSendStatus.OK, room_id=1).encode()
        == "%xt%ms%1%40%1%"
    )
    assert (
        SendMailPacket(
            coins=5,
            status=MailSendStatus.INSUFFICIENT_FUNDS,
            room_id=-1,
        ).encode()
        == "%xt%ms%-1%5%2%"
    )
    assert (
        MailReceivedPacket(
            sender_nickname="dot",
            sender_id=7,
            postcard_type_id=1,
            details="",
            sent_at=100,
            mail_id=3,
            room_id=2,
        ).encode()
        == "%xt%mr%2%dot%7%1%%100%3%"
    )
    assert DeleteMailFromPlayerPacket(remaining=4, room_id=-1).encode() == "%xt%mdp%-1%4%"


def test_mail_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert mail_router.prefix is XtCategory.MAIL
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "l#mst" in keys
    assert "l#mg" in keys
    assert "l#ms" in keys
    assert "l#mc" in keys
    assert "l#md" in keys
    assert "l#mdp" in keys


@pytest.mark.asyncio
async def test_start_list_read_delete_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.mail is not None
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        await engine.mail.send_system(recipient_id=1, postcard_type_id=1, details="hi")

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%l%mst%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == StartMailPacket(unread=1, total=1, room_id=-1).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%l%mg%-1%"),
            deps,
            session=session,
        )
        assert ok
        rows = await engine.mail.list_mail(1)
        assert session.outbound[-1] == GetMailPacket(
            rows=(mail_row_token(rows[0]),),
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%l%mc%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound == []
        assert (await engine.mail.start(1)).unread == 0

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet(f"%xt%l%md%-1%{rows[0].id}%"),
            deps,
            session=session,
        )
        assert ok
        assert (await engine.mail.start(1)).total == 0


@pytest.mark.asyncio
async def test_send_mail_charges_stamp_and_notifies_online() -> None:
    engine = _engine(coins=50)
    assert engine.mail is not None
    assert engine.economy is not None

    sender = _player(1)
    recipient = _player(2)
    s1 = memory_session("s1", sender)
    s2 = memory_session("s2", recipient)
    await engine.attach_session(s1, sender)
    await engine.attach_session(s2, recipient)
    s1.phase = ConnectionPhase.WORLD
    s2.phase = ConnectionPhase.WORLD
    s2.outbound.clear()

    router = build_world_router()
    deps = HandlerDeps().bind(s1, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%l%ms%-1%2%1%"),
        deps,
        session=s1,
    )
    assert ok
    assert (
        s1.outbound[-1]
        == SendMailPacket(
            coins=50 - DEFAULT_POSTCARD_COST,
            status=MailSendStatus.OK,
            room_id=-1,
        ).encode()
    )
    assert await engine.economy.balance(1) == 50 - DEFAULT_POSTCARD_COST
    store = engine.economy.store
    assert isinstance(store, MemoryEconomyStore)
    assert store.ledger[-1].reason is CoinLedgerReason.POSTAL_STAMP

    rows = await engine.mail.list_mail(2)
    assert len(rows) == 1
    assert len(s2.outbound) == 1
    assert s2.outbound[0] == MailReceivedPacket(
        sender_nickname="p1",
        sender_id=1,
        postcard_type_id=1,
        details="",
        sent_at=mail_sent_timestamp(rows[0].sent_at),
        mail_id=rows[0].id,
        room_id=-1,
    ).encode()


@pytest.mark.asyncio
async def test_send_mail_insufficient_unknown_and_full() -> None:
    engine = _engine(coins=0)
    assert engine.mail is not None
    player = _player(1)
    session = memory_session("s1", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%l%ms%-1%2%1%"),
        deps,
        session=session,
    )
    assert ok
    assert (
        session.outbound[-1]
        == SendMailPacket(
            coins=0,
            status=MailSendStatus.INSUFFICIENT_FUNDS,
            room_id=-1,
        ).encode()
    )

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%l%ms%-1%2%999%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == WireError.ITEM_NOT_FOUND.as_packet().encode()

    engine.mail.mailbox_capacity = 0
    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%l%ms%-1%2%32%"),
        deps,
        session=session,
    )
    assert ok
    assert (
        session.outbound[-1]
        == SendMailPacket(
            coins=0,
            status=MailSendStatus.MAILBOX_FULL,
            room_id=-1,
        ).encode()
    )


@pytest.mark.asyncio
async def test_delete_mail_from_player() -> None:
    engine = _engine()
    assert engine.mail is not None
    player = _player(1)
    session = memory_session("s1", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD

    await engine.mail.deliver(
        sender_id=7,
        sender_nickname="dot",
        recipient_id=1,
        postcard_type_id=32,
    )
    await engine.mail.send_system(recipient_id=1, postcard_type_id=1)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%l%mdp%-1%7%"),
        deps,
        session=session,
    )
    assert ok
    assert (
        session.outbound[-1]
        == DeleteMailFromPlayerPacket(remaining=1, room_id=-1).encode()
    )

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%l%mdp%-1%0%"),
        deps,
        session=session,
    )
    assert ok
    assert (
        session.outbound[-1]
        == DeleteMailFromPlayerPacket(remaining=0, room_id=-1).encode()
    )
