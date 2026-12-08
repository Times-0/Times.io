"""OOP XT packet encode shapes (no domain f-strings)."""

from __future__ import annotations

from timesio.protocol.codec import decode_packet
from timesio.protocol.packets import (
    ApPacket,
    DualXtPacket,
    ErrorPacket,
    GpsPacket,
    HeartbeatPacket,
    JrPacket,
    JsPacket,
    LpPacket,
    RpPacket,
)


def test_jr_ap_rp_error_encode() -> None:
    jr = JrPacket(room_id=1, ext_id=100, occupants="1|nick")
    assert jr.encode() == "%xt%jr%1%100%1|nick%"
    assert decode_packet(jr.encode()).action == "jr"

    ap = ApPacket(room_id=1, player_string="1|nick")
    assert ap.encode() == "%xt%ap%1%1|nick%"

    rp = RpPacket(room_id=1, penguin_id=42)
    assert rp.encode() == "%xt%rp%1%42%"

    err = ErrorPacket(code=210, room_id=5)
    assert err.encode() == "%xt%e%5%210%"


def test_join_server_spine_packets() -> None:
    assert JsPacket(penguin_id=7).encode() == "%xt%js%-1%7%0%1%"
    assert GpsPacket().encode() == "%xt%gps%-1%"
    lp = LpPacket(player_string="7|seven", penguin_id=7)
    assert lp.encode() == "%xt%lp%-1%7|seven%7%0%0%0%0%0%0%"
    assert HeartbeatPacket(room_id=3).encode() == "%xt%h%3%"


def test_dual_xt_packet() -> None:
    wire = DualXtPacket(category="u", handler="sp", room_id=1, args=(10, 20)).encode()
    assert wire == "%xt%u%sp%1%10%20%"
    pkt = decode_packet(wire)
    assert pkt.action == "u#sp"
    assert pkt.args == ("10", "20")
