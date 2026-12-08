"""Inbound XT / XML validation → TE00x-class ``ProtocolError`` on fault."""

from __future__ import annotations

from timesio.enums import PacketKind
from timesio.errors import ProtocolError, ProtocolFault
from timesio.protocol.codec import DecodedPacket

_MAX_XT_ARGS = 64
_MAX_RAW_LEN = 8192


def validate_inbound(packet: DecodedPacket) -> None:
    """Raise ``ProtocolError`` when the decoded line is not safely processable."""
    if len(packet.raw) > _MAX_RAW_LEN:
        raise ProtocolError(ProtocolFault.OVERSIZE, "line exceeds limit")

    if packet.kind is PacketKind.UNKNOWN:
        if not packet.raw:
            return  # empty after policy is handled by caller
        raise ProtocolError(ProtocolFault.UNKNOWN, "unrecognized wire shape")

    if packet.kind is PacketKind.POLICY:
        return

    if packet.kind is PacketKind.XML:
        _validate_xml(packet)
        return

    if packet.kind is PacketKind.XT:
        _validate_xt(packet)
        return


def _validate_xml(packet: DecodedPacket) -> None:
    if packet.xml_root_tag is None:
        raise ProtocolError(ProtocolFault.MALFORMED_XML, "missing root")
    # SmartFox sys messages should parse to an action when they matter.
    if packet.xml_root_tag == "msg" and packet.action is None:
        raise ProtocolError(ProtocolFault.MALFORMED_XML, "msg without action")


def _validate_xt(packet: DecodedPacket) -> None:
    if not packet.category:
        raise ProtocolError(ProtocolFault.MALFORMED_XT, "empty category")
    if packet.action is None:
        raise ProtocolError(ProtocolFault.MALFORMED_XT, "missing action")
    if len(packet.args) > _MAX_XT_ARGS:
        raise ProtocolError(ProtocolFault.MALFORMED_XT, "too many args")
    # Dual-form must have a non-empty handler token.
    if "#" in packet.action and not packet.handler:
        raise ProtocolError(ProtocolFault.MALFORMED_XT, "empty dual handler")
