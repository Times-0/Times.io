"""Wire protocol: framing helpers live in gateway; codec/router/packets live here."""

from timesio.enums import PacketKind
from timesio.errors import encode_error
from timesio.protocol.codec import DecodedPacket, decode_packet, encode_xt, encode_xt_parts
from timesio.protocol.packets import (
    AddPlayerPacket,
    ErrorPacket,
    HeartbeatPacket,
    JoinRoomPacket,
    RemovePlayerPacket,
    XtPacket,
)
from timesio.protocol.router import FromPacket, HandlerDeps, PacketRouter
from timesio.protocol.validation import validate_inbound

__all__ = [
    "AddPlayerPacket",
    "DecodedPacket",
    "ErrorPacket",
    "FromPacket",
    "HandlerDeps",
    "HeartbeatPacket",
    "JoinRoomPacket",
    "PacketKind",
    "PacketRouter",
    "RemovePlayerPacket",
    "XtPacket",
    "decode_packet",
    "encode_error",
    "encode_xt",
    "encode_xt_parts",
    "validate_inbound",
]
