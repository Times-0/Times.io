"""Ninja-category (`ni#`) package — Sensei / Card-Jitsu entry stubs.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``ni#gnr`` / ``ni#gnl`` / ``ni#gcd`` / ``ni#gfl`` / ``ni#gwl`` / ``ni#gsl``.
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
from timesio.protocol.handlers.ninja.ranks import get_ninja_ranks  # noqa: E402
from timesio.protocol.handlers.ninja.snow import get_snow_level  # noqa: E402
from timesio.protocol.handlers.ninja.water import get_water_level  # noqa: E402

__all__ = [
    "GetNinjaRanksBody",
    "get_cards",
    "get_fire_level",
    "get_ninja_level",
    "get_ninja_ranks",
    "get_snow_level",
    "get_water_level",
    "ninja_router",
]
