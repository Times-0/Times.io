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
from timesio.protocol.adapters.puffle import (
    WALK_ACK_EMPTY_SLOTS,
    care_puffle_string,
    my_puffles_string,
    player_puffles_string,
    walk_ack_string,
)
from timesio.protocol.adapters.sniff import sniff_capability

__all__ = [
    "BACKYARD_EXT_ID_OFFSET",
    "IGLOO_EXT_ID_OFFSET",
    "WALK_ACK_EMPTY_SLOTS",
    "as2_player_string",
    "as3_player_string",
    "backyard_ext_id",
    "care_puffle_string",
    "decode_join_player_args",
    "ext_id_for_place",
    "igloo_ext_id",
    "my_puffles_string",
    "player_puffles_string",
    "sniff_capability",
    "walk_ack_string",
]
