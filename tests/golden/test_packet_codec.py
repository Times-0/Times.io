"""Golden fixtures for NUL-stripped XT/XML codec stubs."""

from __future__ import annotations

import pytest

from timesio.enums import PacketKind
from timesio.errors import encode_error
from timesio.protocol.codec import (
    build_api_ko,
    build_api_ok,
    build_policy_response,
    build_rndk,
    decode_packet,
    encode_xt,
)


@pytest.mark.parametrize(
    ("raw", "action", "category", "handler", "room_id", "args"),
    [
        ("%xt%h%-1%", "h", "h", "", -1, ()),
        ("%xt%u%h%-1%", "u#h", "u", "h", -1, ()),
        ("%xt%j%js%-1%42%token%", "j#js", "j", "js", -1, ("42", "token")),
        ("%xt%j%jr%1%0%0%100%", "j#jr", "j", "jr", 1, ("0", "0", "100")),
        ("%xt%e%-1%211%", "e", "e", "", -1, ("211",)),
        ("%xt%e%-1%210%", "e", "e", "", -1, ("210",)),
        ("%xt%jr%1%100%", "jr", "jr", "", 1, ("100",)),
        ("%xt%ap%1%1|nick%", "ap", "ap", "", 1, ("1|nick",)),
    ],
)
def test_decode_xt_golden(
    raw: str,
    action: str,
    category: str,
    handler: str,
    room_id: int,
    args: tuple[str, ...],
) -> None:
    pkt = decode_packet(raw)
    assert pkt.kind is PacketKind.XT
    assert pkt.category == category
    assert pkt.handler == handler
    assert pkt.room_id == room_id
    assert pkt.args == args
    assert pkt.action == action


def test_encode_xt_roundtrip_shape() -> None:
    wire = encode_xt("u", "sp", 1, 10, 20)
    assert wire == "%xt%u%sp%1%10%20%"
    pkt = decode_packet(wire)
    assert pkt.action == "u#sp"
    assert pkt.args == ("10", "20")


def test_encode_error_capacity_and_room_full() -> None:
    assert encode_error(211) == "%xt%e%-1%211%"
    assert encode_error(210, room_id=5) == "%xt%e%5%210%"


def test_xml_verchk_and_rndk() -> None:
    ver = decode_packet('<msg t="sys"><body action="verChk" r="0"><ver v="153"/></body></msg>')
    assert ver.kind is PacketKind.XML
    assert ver.action == "verChk"

    rnd = decode_packet('<msg t="sys"><body action="rndK" r="-1"></body></msg>')
    assert rnd.action == "rndK"


def test_policy_and_api_builders() -> None:
    policy = build_policy_response(6112)
    assert 'to-ports="6112"' in policy
    assert "apiOK" in build_api_ok()
    assert "apiKO" in build_api_ko()
    assert "<k>abc</k>" in build_rndk("abc")


def test_policy_request_decode() -> None:
    pkt = decode_packet("<policy-file-request/>")
    assert pkt.kind is PacketKind.POLICY
