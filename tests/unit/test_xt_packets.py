"""OOP XT packet encode shapes (no domain f-strings)."""

from __future__ import annotations

from timesio.protocol.codec import decode_packet
from timesio.protocol.packets import (
    AddPlayerPacket,
    DualXtPacket,
    ErrorPacket,
    GetPlayerStampsPacket,
    HeartbeatPacket,
    JoinRoomPacket,
    JoinServerPacket,
    LoadPlayerPacket,
    RemovePlayerPacket,
)


def test_join_room_add_remove_error_encode() -> None:
    join_room = JoinRoomPacket(room_id=1, ext_id=100, occupants="1|nick")
    assert join_room.encode() == "%xt%jr%1%100%1|nick%"
    assert decode_packet(join_room.encode()).action == "jr"

    add_player = AddPlayerPacket(room_id=1, player_string="1|nick")
    assert add_player.encode() == "%xt%ap%1%1|nick%"

    remove_player = RemovePlayerPacket(room_id=1, penguin_id=42)
    assert remove_player.encode() == "%xt%rp%1%42%"

    err = ErrorPacket(code=210, room_id=5)
    assert err.encode() == "%xt%e%5%210%"


def test_join_server_spine_packets() -> None:
    assert JoinServerPacket(penguin_id=7).encode() == "%xt%js%-1%7%0%1%"
    assert GetPlayerStampsPacket().encode() == "%xt%gps%-1%"
    load_player = LoadPlayerPacket(player_string="7|seven", penguin_id=7)
    assert load_player.encode() == "%xt%lp%-1%7|seven%7%0%0%0%0%0%0%"
    assert HeartbeatPacket(room_id=3).encode() == "%xt%h%3%"


def test_dual_xt_packet() -> None:
    wire = DualXtPacket(category="u", handler="sp", room_id=1, args=(10, 20)).encode()
    assert wire == "%xt%u%sp%1%10%20%"
    pkt = decode_packet(wire)
    assert pkt.action == "u#sp"
    assert pkt.args == ("10", "20")
