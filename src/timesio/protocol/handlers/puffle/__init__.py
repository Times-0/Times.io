"""Puffle-category (`p#`) package — walk, care, list, adopt, interact.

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


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.puffle.adopt import adopt_puffle  # noqa: E402
from timesio.protocol.handlers.puffle.care import (  # noqa: E402
    bath_puffle,
    feed_puffle,
    play_puffle,
    rest_puffle,
    treat_puffle,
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
from timesio.protocol.handlers.puffle.presence import (  # noqa: E402
    move_puffle,
    puffle_frame,
)
from timesio.protocol.handlers.puffle.walk import walk_puffle  # noqa: E402

__all__ = [
    "AdoptPuffleBody",
    "GetPlayerPufflesBody",
    "MovePuffleBody",
    "PuffleFrameBody",
    "PuffleIdBody",
    "TreatPuffleBody",
    "WalkPuffleBody",
    "adopt_puffle",
    "bath_puffle",
    "feed_puffle",
    "get_my_puffles",
    "get_player_puffles",
    "init_interaction_play",
    "init_interaction_rest",
    "interaction_feed",
    "interaction_play",
    "interaction_rest",
    "move_puffle",
    "play_puffle",
    "puffle_frame",
    "puffle_router",
    "rest_puffle",
    "treat_puffle",
    "walk_puffle",
]
