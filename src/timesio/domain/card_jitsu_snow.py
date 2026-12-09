"""Card-Jitsu Snow world-side entry stubs.

Clean-room: Timeline + Club Penguin wiki primary (Snow Dojo ``326``, Snow game
room ``996``, outbound ``mpsk`` handoff); MIT Houdini / Snowflake secondary.
No Timeline GPL copied.

Unlike Fire / Water, Snow has **no** Sensei ``jsen`` room and **no** practice
mats (wiki Snow Dojo; Timeline ``SnowRoom`` / ``MULTIPLAYER_GAMES[996]``). World
server entry is: join ``996`` → emit ``mpsk`` for the external CJS client.
Full board / Tusk battle / Redis ``mp_session`` binding stay deferred.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from timesio.domain.session import Session
from timesio.protocol.packets import MultiplayerSessionKeyPacket, WireEncodable

# Club Penguin / Timeline crumbs (content hydrate may override).
SNOW_DOJO_EXT_ID = 326
CARD_JITSU_SNOW_GAME_EXT_ID = 996
# Timeline ``send('mpsk', hash, 'smart')`` mode token.
CARD_JITSU_SNOW_SESSION_MODE = "smart"


@dataclass
class CardJitsuSnowService:
    """World-side Card-Jitsu Snow session-key stub (external CJS handoff)."""

    def mint_session_token(self) -> str:
        """Opaque ``mpsk`` token.

        Timeline stores a raw key in Redis and wires ``bcrypt(key)``. This stub
        emits a random opaque token only — live Snowflake / Redis binding and
        bcrypt formatting stay deferred.
        """
        return f"{secrets.token_hex(10)}-{secrets.token_hex(10)}"

    async def on_join_snow_game(
        self,
        session: Session,
        *,
        room_ext_id: int,
        room_internal_id: int,
    ) -> list[WireEncodable]:
        """Emit ``mpsk`` when the player lands in Snow game room ``996``."""
        if room_ext_id != CARD_JITSU_SNOW_GAME_EXT_ID:
            return []
        packet = MultiplayerSessionKeyPacket(
            room_id=room_internal_id,
            session_key=self.mint_session_token(),
            mode=CARD_JITSU_SNOW_SESSION_MODE,
        )
        await session.write(packet)
        return [packet]


__all__ = [
    "CARD_JITSU_SNOW_GAME_EXT_ID",
    "CARD_JITSU_SNOW_SESSION_MODE",
    "CardJitsuSnowService",
    "SNOW_DOJO_EXT_ID",
]
