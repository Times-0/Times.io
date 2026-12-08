"""Inbound validation, typed XML, capability sniff, protocol faults."""

from __future__ import annotations

import pytest

from timesio.enums import Capability
from timesio.errors import FeatureNotAvailable, ProtocolError, ProtocolFault, WireError
from timesio.protocol.adapters.sniff import sniff_capability
from timesio.protocol.codec import decode_packet
from timesio.protocol.router import PRE_JS_HANDLED, PacketRouter
from timesio.protocol.validation import validate_inbound
from timesio.protocol.xml_messages import (
    ApiOkResponse,
    LoginRequest,
    PolicyResponse,
    VerChkRequest,
)


def test_validate_malformed_xt_raises_te001() -> None:
    pkt = decode_packet("not-a-packet")
    with pytest.raises(ProtocolError) as exc:
        validate_inbound(pkt)
    assert exc.value.fault is ProtocolFault.UNKNOWN


def test_validate_good_xt_ok() -> None:
    validate_inbound(decode_packet("%xt%u%h%-1%"))


def test_verchk_parses_v_attribute() -> None:
    pkt = decode_packet('<msg t="sys"><body action="verChk" r="0"><ver v="153"/></body></msg>')
    assert VerChkRequest.from_packet(pkt).version == 153
    assert "apiOK" in ApiOkResponse().encode()
    assert 'to-ports="6112"' in PolicyResponse(port=6112).encode()


def test_login_request_parses_nick_pword() -> None:
    raw = (
        '<msg t="sys"><body action="login" r="0">'
        '<login z="w1"><nick>Dot</nick><pword>deadbeef</pword></login>'
        "</body></msg>"
    )
    req = LoginRequest.from_packet(decode_packet(raw))
    assert req.nick == "Dot"
    assert req.pword == "deadbeef"
    assert req.z == "w1"


def test_sniff_capability_pipe_means_as3() -> None:
    assert sniff_capability("plain") is Capability.AS2
    assert sniff_capability("a|b") is Capability.AS3


def test_wire_error_taxonomy_includes_ban_and_funds() -> None:
    assert WireError.BAN_HOURS == 601
    assert WireError.BAN_MINUTES == 602
    assert WireError.INSUFFICIENT_FUNDS == 401
    assert WireError.LOGIN_FAIL.as_packet().encode() == "%xt%e%-1%101%"


@pytest.mark.asyncio
async def test_capability_filter_raises_feature_not_available() -> None:
    from timesio.domain.player import PlayerRuntime
    from timesio.domain.session import memory_session
    from timesio.enums import ConnectionPhase, UserAction, XtCategory

    router = PacketRouter(prefix=XtCategory.USER, phases=(ConnectionPhase.WORLD,))

    @router.on(UserAction.SEND_POSITION, capabilities={Capability.AS3})
    async def move() -> None:
        return None

    player = PlayerRuntime(penguin_id=1, nickname="x", capability=Capability.AS2)
    session = memory_session("s", player)
    with pytest.raises(FeatureNotAvailable):
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%u%sp%1%2%3%"),
            session=session,
        )


@pytest.mark.asyncio
async def test_pre_js_unknown_xt_ignored() -> None:
    from timesio.enums import ConnectionPhase

    router = PacketRouter()
    assert "j#js" in PRE_JS_HANDLED
    ok = await router.dispatch(
        ConnectionPhase.WORLD_PRE_JS,
        decode_packet("%xt%u%sp%1%2%3%"),
    )
    assert ok is True  # ignored, not a hard failure
