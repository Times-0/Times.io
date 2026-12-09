"""Puffle-category (`p#`) package — walk, care, list, adopt, interact, care UX.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.puffle.router import puffle_router


class GetPlayerPufflesBody(BaseModel):
    """``p#pg`` args: owner penguin id."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int


class WalkPuffleBody(BaseModel):
    """``p#pw`` args: puffle id + walk flag (1 start / 0 stop)."""

    model_config = ConfigDict(frozen=True)

    puffle_id: int
    walking: int = 1


class PuffleIdBody(BaseModel):
    """Single-arg care / play / rest / bath / feed body."""

    model_config = ConfigDict(frozen=True)

    puffle_id: int


class TreatPuffleBody(BaseModel):
    """``p#pt`` args: puffle id + treat id."""

    model_config = ConfigDict(frozen=True)

    puffle_id: int
    treat_id: int = 0


class MovePuffleBody(BaseModel):
    """``p#pm`` / interact init args: puffle id + x/y."""

    model_config = ConfigDict(frozen=True)

    puffle_id: int
    x: int
    y: int


class PuffleFrameBody(BaseModel):
    """``p#ps`` args: puffle id + frame."""

    model_config = ConfigDict(frozen=True)

    puffle_id: int
    frame: int


class AdoptPuffleBody(BaseModel):
    """``p#pn`` args: type id + name."""

    model_config = ConfigDict(frozen=True)

    puffle_type_id: int
    name: str = Field(min_length=1, max_length=16)


class CareItemIdBody(BaseModel):
    """``p#papi`` args: care-item catalog id."""

    model_config = ConfigDict(frozen=True)

    item_id: int = Field(ge=1)


class DeliverCareItemBody(BaseModel):
    """``p#pcid`` args: target puffle + care-item id."""

    model_config = ConfigDict(frozen=True)

    puffle_id: int
    item_id: int = Field(ge=1)


class CheckPuffleNameBody(BaseModel):
    """``p#checkpufflename`` / ``p#pcn`` args: proposed name."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1, max_length=16)


class PuffleTrickBody(BaseModel):
    """``p#puffletrick`` args: trick animation id."""

    model_config = ConfigDict(frozen=True)

    trick_id: int = Field(ge=0)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.puffle.adopt import adopt_puffle  # noqa: E402
from timesio.protocol.handlers.puffle.care import (  # noqa: E402
    bath_puffle,
    feed_puffle,
    play_puffle,
    rest_puffle,
    treat_puffle,
)
from timesio.protocol.handlers.puffle.care_items import (  # noqa: E402
    add_puffle_care_item,
    care_item_delivered,
    get_puffle_care_items,
)
from timesio.protocol.handlers.puffle.handler_flag import (  # noqa: E402
    get_puffle_handler,
    set_puffle_handler,
)
from timesio.protocol.handlers.puffle.interact import (  # noqa: E402
    init_interaction_play,
    init_interaction_rest,
    interaction_feed,
    interaction_play,
    interaction_rest,
)
from timesio.protocol.handlers.puffle.inventory import (  # noqa: E402
    get_my_puffles,
    get_player_puffles,
)
from timesio.protocol.handlers.puffle.name import (  # noqa: E402
    check_puffle_name_full,
    check_puffle_name_short,
)
from timesio.protocol.handlers.puffle.presence import (  # noqa: E402
    move_puffle,
    puffle_frame,
)
from timesio.protocol.handlers.puffle.stats import get_my_puffle_stats  # noqa: E402
from timesio.protocol.handlers.puffle.trick import puffle_trick  # noqa: E402
from timesio.protocol.handlers.puffle.walk import walk_puffle  # noqa: E402

__all__ = [
    "AdoptPuffleBody",
    "CareItemIdBody",
    "CheckPuffleNameBody",
    "DeliverCareItemBody",
    "GetPlayerPufflesBody",
    "MovePuffleBody",
    "PuffleFrameBody",
    "PuffleIdBody",
    "PuffleTrickBody",
    "TreatPuffleBody",
    "WalkPuffleBody",
    "add_puffle_care_item",
    "adopt_puffle",
    "bath_puffle",
    "care_item_delivered",
    "check_puffle_name_full",
    "check_puffle_name_short",
    "feed_puffle",
    "get_my_puffle_stats",
    "get_my_puffles",
    "get_player_puffles",
    "get_puffle_care_items",
    "get_puffle_handler",
    "init_interaction_play",
    "init_interaction_rest",
    "interaction_feed",
    "interaction_play",
    "interaction_rest",
    "move_puffle",
    "play_puffle",
    "puffle_frame",
    "puffle_router",
    "puffle_trick",
    "rest_puffle",
    "set_puffle_handler",
    "treat_puffle",
    "walk_puffle",
]
