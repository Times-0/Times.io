"""Unit tests for RoomService join/leave/capacity/broadcast/disconnect."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomDefinition, RoomService
from timesio.domain.session import memory_session
from timesio.enums import Capability, RoomKind
from timesio.errors import RoomError
from timesio.protocol.adapters.as2 import AS2_PUFFLE_TAIL_MARKER


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


@pytest.fixture
def rooms() -> RoomService:
    svc = RoomService()
    svc.register(
        RoomDefinition(internal_id=1, ext_id=100, name="town", max_users=2, kind=RoomKind.PLACE)
    )
    svc.register(
        RoomDefinition(
            internal_id=2,
            ext_id=200,
            name="vip",
            max_users=10,
            member_only=True,
            kind=RoomKind.PLACE,
        )
    )
    svc.register(
        RoomDefinition(
            internal_id=3,
            ext_id=300,
            name="gear",
            max_users=10,
            required_item=413,
            kind=RoomKind.PLACE,
        )
    )
    svc.register(
        RoomDefinition(
            internal_id=9,
            ext_id=900,
            name="arena",
            max_users=4,
            kind=RoomKind.MATCH_ARENA,
        )
    )
    return svc


@pytest.mark.asyncio
async def test_join_leave_and_broadcast(rooms: RoomService) -> None:
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))

    result = await rooms.join(a, 100, x=5, y=6)
    assert not isinstance(result, RoomError)
    assert a.player is not None
    assert a.player.room_id == 1
    assert any(p.startswith("%xt%jr%1%100%") for p in a.outbound)

    result_b = await rooms.join(b, 100, x=1, y=1)
    assert not isinstance(result_b, RoomError)
    assert any(p.startswith("%xt%ap%1%") for p in a.outbound)

    delivered = await rooms.broadcast(result_b.room, "%xt%sp%1%2%9%9%")
    assert {s.session_id for s in delivered} == {"a", "b"}

    leave = await rooms.leave(a)
    assert leave.room is not None
    assert 1 not in leave.room.occupants
    assert any(p == "%xt%rp%1%1%" for p in b.outbound)


@pytest.mark.asyncio
async def test_capacity_full_returns_210(rooms: RoomService) -> None:
    await rooms.join(memory_session("a", _player(1)), 100)
    await rooms.join(memory_session("b", _player(2)), 100)
    err = await rooms.join(memory_session("c", _player(3)), 100)
    assert err is RoomError.FULL
    assert rooms.error_packet(RoomError.FULL) == "%xt%e%-1%210%"


@pytest.mark.asyncio
async def test_member_only_and_required_item(rooms: RoomService) -> None:
    err = await rooms.join(memory_session("a", _player(1)), 200)
    assert err is RoomError.MEMBER_ONLY

    member = _player(2, is_member=True)
    ok = await rooms.join(memory_session("b", member), 200)
    assert not isinstance(ok, RoomError)

    err_item = await rooms.join(memory_session("c", _player(3)), 300)
    assert err_item is RoomError.MISSING_ITEM

    geared = _player(4, inventory={413})
    ok_item = await rooms.join(memory_session("d", geared), 300)
    assert not isinstance(ok_item, RoomError)


@pytest.mark.asyncio
async def test_match_arena_jr_rejected_and_busy(rooms: RoomService) -> None:
    err = await rooms.join(memory_session("a", _player(1)), 900)
    assert err is RoomError.WRONG_TYPE

    busy = _player(2, waddling=True)
    err_busy = await rooms.join(memory_session("b", busy), 100)
    assert err_busy is RoomError.BUSY


@pytest.mark.asyncio
async def test_stealth_hidden_from_occupants_but_self_sees_ap_path(rooms: RoomService) -> None:
    normal = memory_session("n", _player(1))
    stealth = memory_session("s", _player(2, moderator=2))

    await rooms.join(normal, 100)
    result = await rooms.join(stealth, 100)
    assert not isinstance(result, RoomError)

    # Others should not receive ap for stealth join.
    assert not any(p.startswith("%xt%ap%") and "|p2|" in p for p in normal.outbound)

    room = rooms.get_by_ext(100)
    assert room is not None
    visible_to_normal = room.occupants_string(viewer=normal.player)
    assert "p2" not in visible_to_normal
    visible_to_self = room.occupants_string(viewer=stealth.player)
    assert "p2" in visible_to_self


@pytest.mark.asyncio
async def test_disconnect_cleans_room(rooms: RoomService) -> None:
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await rooms.join(a, 100)
    await rooms.join(b, 100)
    await rooms.disconnect(a)
    room = rooms.get_by_ext(100)
    assert room is not None
    assert 1 not in room.occupants
    assert rooms.room_of(1) is None
    assert a.closed is True
    assert any(p == "%xt%rp%1%1%" for p in b.outbound)


@pytest.mark.asyncio
async def test_switch_rooms_leaves_old(rooms: RoomService) -> None:
    rooms.register(
        RoomDefinition(internal_id=10, ext_id=110, name="coffee", max_users=10)
    )
    s = memory_session("a", _player(1))
    await rooms.join(s, 100)
    await rooms.join(s, 110)
    assert rooms.room_of(1) is rooms.get_by_ext(110)
    assert 1 not in rooms.get_by_ext(100).occupants  # type: ignore[union-attr]


@pytest.mark.asyncio
async def test_move_and_emote_broadcast(rooms: RoomService) -> None:
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await rooms.join(a, 100)
    await rooms.join(b, 100)
    a.outbound.clear()
    b.outbound.clear()

    delivered = await rooms.move(a, 40, 50)
    assert {s.session_id for s in delivered} == {"a", "b"}
    assert a.player is not None
    assert a.player.x == 40 and a.player.y == 50
    assert "%xt%sp%1%1%40%50%" in a.outbound
    assert "%xt%sp%1%1%40%50%" in b.outbound

    a.outbound.clear()
    b.outbound.clear()
    await rooms.send_emote(a, 12)
    assert "%xt%se%1%1%12%" in a.outbound
    assert "%xt%se%1%1%12%" in b.outbound

    a.outbound.clear()
    await rooms.set_frame(a, 5)
    assert a.player.frame == 5
    assert "%xt%sf%1%1%5%" in a.outbound

    a.outbound.clear()
    await rooms.send_action(a, 3)
    assert "%xt%sa%1%1%3%" in a.outbound

    a.outbound.clear()
    await rooms.send_safe(a, 4)
    assert "%xt%ss%1%1%4%" in a.outbound

    a.outbound.clear()
    b.outbound.clear()
    await rooms.send_snowball(a, 8, 9)
    assert "%xt%sb%1%1%8%9%" in a.outbound
    assert "%xt%sb%1%1%8%9%" in b.outbound

    a.outbound.clear()
    b.outbound.clear()
    await rooms.send_joke(a, 7)
    assert "%xt%sj%1%1%7%" in a.outbound
    assert "%xt%sj%1%1%7%" in b.outbound

    a.outbound.clear()
    await rooms.send_stage_line(a, 3)
    assert "%xt%sl%1%1%3%" in a.outbound

    a.outbound.clear()
    await rooms.send_tour_guide(a, 9)
    assert "%xt%sg%1%1%9%" in a.outbound

    a.outbound.clear()
    await rooms.follow_path(a, 5)
    assert "%xt%followpath%1%1%5%" in a.outbound


@pytest.mark.asyncio
async def test_user_actions_noop_when_not_in_room(rooms: RoomService) -> None:
    s = memory_session("a", _player(1))
    assert await rooms.move(s, 1, 2) == []
    assert await rooms.send_emote(s, 1) == []
    assert await rooms.send_joke(s, 1) == []
    assert await rooms.follow_path(s, 1) == []


@pytest.mark.asyncio
async def test_join_broadcast_dual_capability_player_strings(rooms: RoomService) -> None:
    """``jr`` / ``ap`` carry capability-specific player_string layouts."""
    as2 = memory_session(
        "as2",
        _player(
            1,
            capability=Capability.AS2,
            ninja_rank=9,
            walking_puffle_type=8,
            walking_puffle_id=7,
        ),
    )
    as3 = memory_session(
        "as3",
        _player(
            2,
            capability=Capability.AS3,
            ninja_rank=9,
            walking_puffle_type=8,
            walking_puffle_id=7,
        ),
    )

    result_a = await rooms.join(as2, 100, x=1, y=2)
    assert not isinstance(result_a, RoomError)
    jr_as2 = next(p for p in as2.outbound if p.startswith("%xt%jr%"))
    as2_string = as2.player.player_string() if as2.player else ""
    assert as2_string in jr_as2
    assert as2_string.endswith(f"|{AS2_PUFFLE_TAIL_MARKER}")
    assert "|9|8|7" not in as2_string

    as2.outbound.clear()
    result_b = await rooms.join(as3, 100, x=3, y=4)
    assert not isinstance(result_b, RoomError)
    as3_string = as3.player.player_string() if as3.player else ""
    assert as3_string.endswith("|9|8|7")
    ap_to_as2 = next(p for p in as2.outbound if p.startswith("%xt%ap%"))
    assert as3_string in ap_to_as2

    jr_as3 = next(p for p in as3.outbound if p.startswith("%xt%jr%"))
    # Joiner sees self + other occupants with each player's own layout.
    assert as2_string in jr_as3
    assert as3_string in jr_as3
