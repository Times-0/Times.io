"""Solo mini-game XT stubs — shared session + representative titles.

Category package: shared enter / score / leave surface with sibling modules
per title (Cart Surfer, Ice Fishing, Bean Counters, Puffle Round-Up,
Hydro-Hopper, Jet Pack Adventure, Thin Ice, Pizzatron 3000, Catchin' Waves,
Aqua Grabber, Paint By Letters books 917–919, DJ3K, Puffle Launch, Smoothie
Smash, Bits & Bolts, Pufflescape, Dance Contest, System Defender arcade).
Wire spans ``j#jg`` and ``z#zo`` / ``z#lz`` (handlers register onto join +
waddle routers). System Defender medals remain on ``f#epfgrantreward``.
Astro Barrier room 900 stays deferred (stub match arena owns that ``ext_id``).

Opcode discovery (clean-room; no GPL Timeline copy):
- Club Penguin Protocol wiki Standard Packets ``j#jg`` (Join Game)
- MIT Houdini ``houdini/handlers/games/__init__.py`` ``XTPacket('zo', ext='z')``
- Leave-game ``z#lz`` from Times.io behavior inventory (restore previous place)

Deferred arcade titles are listed in ``docs/deferred-pipeline.md`` item 6b.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.protocol.handlers.join import JoinArcadeGameBody


class GameOverBody(BaseModel):
    """``z#zo`` args: client-reported score for solo settle."""

    model_config = ConfigDict(frozen=True)

    score: int


# Handlers + sibling title modules register after shared bodies exist.
from timesio.protocol.handlers.game import aqua_grabber as aqua_grabber  # noqa: E402
from timesio.protocol.handlers.game import bean_counters as bean_counters  # noqa: E402
from timesio.protocol.handlers.game import bits_and_bolts as bits_and_bolts  # noqa: E402
from timesio.protocol.handlers.game import cart_surfer as cart_surfer  # noqa: E402
from timesio.protocol.handlers.game import catchin_waves as catchin_waves  # noqa: E402
from timesio.protocol.handlers.game import dance_contest as dance_contest  # noqa: E402
from timesio.protocol.handlers.game import dj3k as dj3k  # noqa: E402
from timesio.protocol.handlers.game import hydro_hopper as hydro_hopper  # noqa: E402
from timesio.protocol.handlers.game import ice_fishing as ice_fishing  # noqa: E402
from timesio.protocol.handlers.game import jet_pack as jet_pack  # noqa: E402
from timesio.protocol.handlers.game import paint_by_letters as paint_by_letters  # noqa: E402
from timesio.protocol.handlers.game import (  # noqa: E402
    paint_by_letters_book2 as paint_by_letters_book2,
)
from timesio.protocol.handlers.game import (  # noqa: E402
    paint_by_letters_book3 as paint_by_letters_book3,
)
from timesio.protocol.handlers.game import pizzatron as pizzatron  # noqa: E402
from timesio.protocol.handlers.game import puffle_launch as puffle_launch  # noqa: E402
from timesio.protocol.handlers.game import puffle_roundup as puffle_roundup  # noqa: E402
from timesio.protocol.handlers.game import pufflescape as pufflescape  # noqa: E402
from timesio.protocol.handlers.game import smoothie_smash as smoothie_smash  # noqa: E402
from timesio.protocol.handlers.game import system_defender as system_defender  # noqa: E402
from timesio.protocol.handlers.game import thin_ice as thin_ice  # noqa: E402
from timesio.protocol.handlers.game.session import (  # noqa: E402
    game_over,
    join_arcade_game,
    leave_arcade_game,
)

__all__ = [
    "GameOverBody",
    "JoinArcadeGameBody",
    "aqua_grabber",
    "bean_counters",
    "bits_and_bolts",
    "cart_surfer",
    "catchin_waves",
    "dance_contest",
    "dj3k",
    "game_over",
    "hydro_hopper",
    "ice_fishing",
    "jet_pack",
    "join_arcade_game",
    "leave_arcade_game",
    "paint_by_letters",
    "paint_by_letters_book2",
    "paint_by_letters_book3",
    "pizzatron",
    "puffle_launch",
    "puffle_roundup",
    "pufflescape",
    "smoothie_smash",
    "system_defender",
    "thin_ice",
]
