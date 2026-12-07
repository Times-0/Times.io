"""Pure XT / XML packet codec stubs with golden-testable wire shapes.

Clean-room: shapes match documented CP/SmartFox wire behavior; no Timeline source.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from xml.etree import ElementTree as ET

XT_PREFIX = "%xt%"
_XT_RE = re.compile(r"^%xt%(?P<body>.*)%$")


class PacketKind(StrEnum):
    XML = "xml"
    XT = "xt"
    POLICY = "policy"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class DecodedPacket:
    kind: PacketKind
    raw: str
    action: str | None = None
    category: str | None = None
    handler: str | None = None
    room_id: int | None = None
    args: tuple[str, ...] = ()
    xml_root_tag: str | None = None


def encode_xt(category: str, handler: str, room_id: int, *args: object) -> str:
    """Build ``%xt%<category>%<handler>%<roomInternalId>%...%`` without trailing NUL."""
    parts = [category, handler, str(room_id), *[str(a) for a in args]]
    return XT_PREFIX + "%".join(parts) + "%"


def encode_error(code: int, room_id: int = -1) -> str:
    """XT error packet ``%xt%e%<room>%<code>%``."""
    return f"%xt%e%{room_id}%{code}%"


def decode_packet(line: str) -> DecodedPacket:
    """Decode one NUL-stripped line into a structured packet."""
    text = line.strip("\x00")
    if not text:
        return DecodedPacket(kind=PacketKind.UNKNOWN, raw=text)

    if text.startswith("<policy-file-request") or text == "<policy-file-request/>":
        return DecodedPacket(kind=PacketKind.POLICY, raw=text, action="policy")

    if text.startswith("%xt%"):
        return _decode_xt(text)

    if text.startswith("<"):
        return _decode_xml(text)

    return DecodedPacket(kind=PacketKind.UNKNOWN, raw=text)


def _is_int_token(value: str) -> bool:
    if not value:
        return False
    if value[0] in "+-":
        return value[1:].isdigit()
    return value.isdigit()


def _decode_xt(text: str) -> DecodedPacket:
    match = _XT_RE.match(text)
    if match is None:
        return DecodedPacket(kind=PacketKind.UNKNOWN, raw=text)
    body = match.group("body")
    parts = body.split("%")
    if len(parts) < 2:
        return DecodedPacket(kind=PacketKind.UNKNOWN, raw=text)

    category = parts[0]

    # Single-opcode responses/requests: %xt%<op>%<room>%...%  (e/jr/ap/rp/h/…)
    if _is_int_token(parts[1]):
        room_id = int(parts[1])
        return DecodedPacket(
            kind=PacketKind.XT,
            raw=text,
            category=category,
            handler="",
            room_id=room_id,
            args=tuple(parts[2:]),
            action=category,
        )

    # Dual form: %xt%<category>%<handler>%<room>%...%
    handler = parts[1]
    dual_room: int | None = None
    dual_args: tuple[str, ...]
    if len(parts) >= 3 and parts[2] != "":
        if _is_int_token(parts[2]):
            dual_room = int(parts[2])
            dual_args = tuple(parts[3:])
        else:
            dual_args = tuple(parts[2:])
    else:
        dual_args = tuple(parts[2:])
    return DecodedPacket(
        kind=PacketKind.XT,
        raw=text,
        category=category,
        handler=handler,
        room_id=dual_room,
        args=dual_args,
        action=f"{category}#{handler}",
    )


def _decode_xml(text: str) -> DecodedPacket:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return DecodedPacket(kind=PacketKind.UNKNOWN, raw=text)

    action = root.attrib.get("action")
    if action is None:
        body = root.find("body")
        if body is not None:
            action = body.attrib.get("action")
    return DecodedPacket(
        kind=PacketKind.XML,
        raw=text,
        action=action,
        xml_root_tag=root.tag,
    )


def build_policy_response(port: int) -> str:
    """Minimal cross-domain policy allowing the listening port."""
    return (
        '<?xml version="1.0"?>'
        '<!DOCTYPE cross-domain-policy SYSTEM "http://www.adobe.com/xml/dtds/cross-domain-policy.dtd">'
        "<cross-domain-policy>"
        '<allow-access-from domain="*" to-ports="'
        f'{port}"/>'
        "</cross-domain-policy>"
    )


def build_api_ok() -> str:
    return '<msg t="sys"><body action="apiOK" r="0"></body></msg>'


def build_api_ko() -> str:
    return '<msg t="sys"><body action="apiKO" r="0"></body></msg>'


def build_rndk(key: str) -> str:
    return f'<msg t="sys"><body action="rndK" r="-1"><k>{key}</k></body></msg>'
