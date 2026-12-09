"""Ninja-category (`ni#`) package — Sensei entry + Card-Jitsu mat stubs.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``ni#gnr`` / ``ni#gnl`` / ``ni#gcd`` / ``ni#gfl`` / ``ni#gwl`` / ``ni#gsl``.
Mat matchmaking / Sensei join / igloo mats use ``z#jmm`` / ``lmm`` / ``jsen`` /
``gwcj`` and register on ``waddle_router`` from sibling modules here.
Wire category ``ni`` is ninja; ignore/block list owns ``n#``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.ninja.router import ninja_router


class GetNinjaRanksBody(BaseModel):
    """``ni#gnr`` args: penguin id whose ninja ranks to load."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.ninja.cards import get_cards  # noqa: E402
from timesio.protocol.handlers.ninja.fire import get_fire_level  # noqa: E402
from timesio.protocol.handlers.ninja.level import get_ninja_level  # noqa: E402
from timesio.protocol.handlers.ninja.mat import (  # noqa: E402
    GetCardJitsuMatBody,
    get_card_jitsu_mat,
)
from timesio.protocol.handlers.ninja.matchmaking import (  # noqa: E402
    join_card_matchmaking,
    leave_card_matchmaking,
)
from timesio.protocol.handlers.ninja.ranks import get_ninja_ranks  # noqa: E402
from timesio.protocol.handlers.ninja.sensei_match import join_sensei_match  # noqa: E402
from timesio.protocol.handlers.ninja.snow import get_snow_level  # noqa: E402
from timesio.protocol.handlers.ninja.water import get_water_level  # noqa: E402

__all__ = [
    "GetCardJitsuMatBody",
    "GetNinjaRanksBody",
    "get_card_jitsu_mat",
    "get_cards",
    "get_fire_level",
    "get_ninja_level",
    "get_ninja_ranks",
    "get_snow_level",
    "get_water_level",
    "join_card_matchmaking",
    "join_sensei_match",
    "leave_card_matchmaking",
    "ninja_router",
]
