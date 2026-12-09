"""AS2 / AS3 thin adapters — wire layout only; domain stays shared."""

from timesio.protocol.adapters.as2 import as2_player_string
from timesio.protocol.adapters.as3 import as3_player_string
from timesio.protocol.adapters.furniture import (
    AS3_INVENTORY_TIMESTAMP,
    active_igloo_details_string,
    as3_furniture_inventory_string,
    furniture_layout_string,
    legacy_igloo_details_string,
    owned_furniture_string,
    parse_furniture_args,
    parse_placement_token,
    placement_token,
)
from timesio.protocol.adapters.igloo import (
    BACKYARD_EXT_ID_OFFSET,
    IGLOO_EXT_ID_OFFSET,
    backyard_ext_id,
    decode_join_player_args,
    ext_id_for_place,
    igloo_ext_id,
)
from timesio.protocol.adapters.inventory import inventory_item_ids, parse_item_id
from timesio.protocol.adapters.mail import (
    mail_row_token,
    mail_row_tokens,
    mail_sent_timestamp,
    parse_non_negative_id,
    parse_positive_id,
)
from timesio.protocol.adapters.puffle import (
    WALK_ACK_EMPTY_SLOTS,
    care_delivery_string,
    care_items_string,
    care_puffle_string,
    my_puffle_stats_string,
    my_puffles_string,
    player_puffles_string,
    walk_ack_string,
)
from timesio.protocol.adapters.sniff import sniff_capability
from timesio.protocol.adapters.stamp import (
    parse_penguin_id,
    parse_stamp_id,
    stamp_id_tuple,
    stamps_pipe_string,
)

__all__ = [
    "AS3_INVENTORY_TIMESTAMP",
    "BACKYARD_EXT_ID_OFFSET",
    "IGLOO_EXT_ID_OFFSET",
    "WALK_ACK_EMPTY_SLOTS",
    "active_igloo_details_string",
    "as2_player_string",
    "as3_furniture_inventory_string",
    "as3_player_string",
    "backyard_ext_id",
    "care_delivery_string",
    "care_items_string",
    "care_puffle_string",
    "decode_join_player_args",
    "ext_id_for_place",
    "furniture_layout_string",
    "igloo_ext_id",
    "inventory_item_ids",
    "legacy_igloo_details_string",
    "mail_row_token",
    "mail_row_tokens",
    "mail_sent_timestamp",
    "my_puffle_stats_string",
    "my_puffles_string",
    "owned_furniture_string",
    "parse_furniture_args",
    "parse_item_id",
    "parse_non_negative_id",
    "parse_penguin_id",
    "parse_placement_token",
    "parse_positive_id",
    "parse_stamp_id",
    "placement_token",
    "player_puffles_string",
    "sniff_capability",
    "stamp_id_tuple",
    "stamps_pipe_string",
    "walk_ack_string",
]
