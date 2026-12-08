"""AS2 / AS3 thin adapters — wire layout only; domain stays shared."""

from timesio.protocol.adapters.as2 import as2_player_string
from timesio.protocol.adapters.as3 import as3_player_string
from timesio.protocol.adapters.igloo import (
    BACKYARD_EXT_ID_OFFSET,
    IGLOO_EXT_ID_OFFSET,
    backyard_ext_id,
    decode_join_player_args,
    ext_id_for_place,
    igloo_ext_id,
)
from timesio.protocol.adapters.sniff import sniff_capability

__all__ = [
    "BACKYARD_EXT_ID_OFFSET",
    "IGLOO_EXT_ID_OFFSET",
    "as2_player_string",
    "as3_player_string",
    "backyard_ext_id",
    "decode_join_player_args",
    "ext_id_for_place",
    "igloo_ext_id",
    "sniff_capability",
]
