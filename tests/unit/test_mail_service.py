"""MailService domain: start / list / send / read / delete."""

from __future__ import annotations

import pytest

from timesio.domain.mail import (
    DEFAULT_POSTCARD_COST,
    MAILBOX_CAPACITY,
    MailError,
    MailService,
    MemoryMailStore,
    PostcardCatalogEntry,
)
from timesio.enums import MailSendStatus
from timesio.errors import WireError


def _catalog() -> dict[int, PostcardCatalogEntry]:
    return {
        1: PostcardCatalogEntry(id=1, name="Hello", cost=DEFAULT_POSTCARD_COST),
        32: PostcardCatalogEntry(id=32, name="Free", cost=0),
        99: PostcardCatalogEntry(id=99, name="Fancy", cost=25),
    }


@pytest.mark.asyncio
async def test_start_list_read_delete_flow() -> None:
    service = MailService(store=MemoryMailStore())
    service.bind_catalog(_catalog())

    counts = await service.start(1)
    assert counts.unread == 0
    assert counts.total == 0

    sent = await service.send(
        sender_id=2,
        sender_nickname="bob",
        recipient_id=1,
        postcard_type_id=1,
        coins=100,
    )
    assert sent.status is MailSendStatus.OK
    assert sent.cost == DEFAULT_POSTCARD_COST
    assert sent.coins == 90
    assert sent.message is not None
    assert sent.message.opened is False

    counts = await service.start(1)
    assert counts.unread == 1
    assert counts.total == 1

    rows = await service.list_mail(1)
    assert len(rows) == 1
    assert rows[0].sender_nickname == "bob"
    assert rows[0].postcard_type_id == 1

    await service.mark_read(1)
    counts = await service.start(1)
    assert counts.unread == 0
    assert counts.total == 1
    assert (await service.list_mail(1))[0].opened is True

    assert await service.delete(1, rows[0].id) is True
    assert await service.delete(1, rows[0].id) is False
    assert (await service.start(1)).total == 0


@pytest.mark.asyncio
async def test_send_funds_full_and_unknown() -> None:
    store = MemoryMailStore()
    service = MailService(store=store, mailbox_capacity=2)
    service.bind_catalog(_catalog())

    broke = await service.send(
        sender_id=1,
        sender_nickname="a",
        recipient_id=2,
        postcard_type_id=1,
        coins=5,
    )
    assert broke.status is MailSendStatus.INSUFFICIENT_FUNDS
    assert broke.message is None

    free = await service.send(
        sender_id=1,
        sender_nickname="a",
        recipient_id=2,
        postcard_type_id=32,
        coins=0,
    )
    assert free.status is MailSendStatus.OK
    assert free.cost == 0

    await service.send(
        sender_id=1,
        sender_nickname="a",
        recipient_id=2,
        postcard_type_id=32,
        coins=0,
    )
    full = await service.send(
        sender_id=1,
        sender_nickname="a",
        recipient_id=2,
        postcard_type_id=32,
        coins=0,
    )
    assert full.status is MailSendStatus.MAILBOX_FULL
    assert service.mailbox_capacity == 2

    with pytest.raises(MailError) as missing:
        await service.send(
            sender_id=1,
            sender_nickname="a",
            recipient_id=3,
            postcard_type_id=404,
            coins=100,
        )
    assert missing.value.wire is WireError.ITEM_NOT_FOUND


@pytest.mark.asyncio
async def test_delete_from_player_and_system() -> None:
    service = MailService(store=MemoryMailStore())
    service.bind_catalog(_catalog())

    await service.send(
        sender_id=7,
        sender_nickname="dot",
        recipient_id=1,
        postcard_type_id=32,
        coins=0,
    )
    await service.send(
        sender_id=7,
        sender_nickname="dot",
        recipient_id=1,
        postcard_type_id=32,
        coins=0,
    )
    await service.send_system(recipient_id=1, postcard_type_id=1, details="pay")

    remaining = await service.delete_from_player(1, 7)
    assert remaining.total == 1
    rows = await service.list_mail(1)
    assert rows[0].sender_id is None
    assert rows[0].sender_nickname == "sys"

    remaining = await service.delete_from_player(1, 0)
    assert remaining.total == 0


@pytest.mark.asyncio
async def test_default_mailbox_capacity_constant() -> None:
    assert MAILBOX_CAPACITY == 100
    assert DEFAULT_POSTCARD_COST == 10
