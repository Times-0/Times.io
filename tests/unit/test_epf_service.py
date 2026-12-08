"""EPF / field-ops domain service."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.epf import (
    FIELD_OP_COMPLETION_MEDALS,
    EpfError,
    EpfService,
    MemoryEpfStore,
)
from timesio.domain.inventory import InventoryService, MemoryInventoryStore
from timesio.enums import FieldOpStatus, ItemKind
from timesio.errors import WireError


def _service() -> EpfService:
    inventory = InventoryService(store=MemoryInventoryStore())
    inventory.bind_catalog(
        [
            ItemDefinition(
                id=430,
                name="EPF Suit",
                kind=ItemKind.BODY,
                cost=2,
                is_epf=True,
            ),
            ItemDefinition(
                id=1,
                name="Blue",
                kind=ItemKind.COLOR,
                cost=0,
                is_epf=False,
            ),
        ]
    )
    return EpfService(store=MemoryEpfStore(), inventory=inventory)


@pytest.mark.asyncio
async def test_activate_agent_and_points() -> None:
    epf = _service()
    assert not await epf.is_agent(7)
    state = await epf.activate_agent(7)
    assert state.is_agent
    assert await epf.is_agent(7)
    again = await epf.activate_agent(7)
    assert again.is_agent
    career, medals = await epf.get_points(7)
    assert career == 0
    assert medals == 0


@pytest.mark.asyncio
async def test_field_op_advance_awards_medals_and_weekly_reset() -> None:
    epf = _service()
    await epf.activate_agent(3)
    monday = date(2026, 12, 7)  # Monday
    status = await epf.get_field_op_status(3, today=monday)
    assert status is FieldOpStatus.IDLE

    step1 = await epf.set_field_op_status(
        3,
        1,
        today=monday,
        now=datetime(2026, 12, 7, 12, tzinfo=UTC),
    )
    assert step1.state.field_op_status is FieldOpStatus.ACTIVE
    assert not step1.completed

    step2 = await epf.set_field_op_status(
        3,
        2,
        today=monday,
        now=datetime(2026, 12, 7, 13, tzinfo=UTC),
    )
    assert step2.completed
    assert step2.state.field_op_status is FieldOpStatus.COMPLETE
    assert step2.state.career_medals == FIELD_OP_COMPLETION_MEDALS
    assert step2.state.agent_medals == FIELD_OP_COMPLETION_MEDALS

    with pytest.raises(EpfError):
        await epf.set_field_op_status(3, 2, today=monday)

    next_week = monday + timedelta(days=7)
    reset = await epf.get_field_op_status(3, today=next_week)
    assert reset is FieldOpStatus.IDLE


@pytest.mark.asyncio
async def test_buy_epf_item_spends_medals() -> None:
    epf = _service()
    await epf.activate_agent(9)
    await epf.set_field_op_status(9, 1)
    await epf.set_field_op_status(9, 2)
    result = await epf.buy_item(9, 430)
    assert result.item_id == 430
    assert result.agent_medals == FIELD_OP_COMPLETION_MEDALS - 2
    assert await epf.inventory.owns(9, 430)  # type: ignore[union-attr]

    with pytest.raises(EpfError) as already:
        await epf.buy_item(9, 430)
    assert already.value.wire is WireError.ALREADY_OWNED

    with pytest.raises(EpfError) as not_epf:
        await epf.buy_item(9, 1)
    assert not_epf.value.wire is WireError.ITEM_NOT_FOUND


@pytest.mark.asyncio
async def test_com_messages_unread_flag() -> None:
    epf = _service()
    await epf.activate_agent(2)
    await epf.seed_com_messages([("Hello agent", 1), ("Field update", 2)])
    has_unread, rows = await epf.list_com_messages(2, mark_read=True)
    assert has_unread
    assert len(rows) == 2
    assert "|" in rows[0].wire_token()
    again, _rows = await epf.list_com_messages(2, mark_read=False)
    assert not again
