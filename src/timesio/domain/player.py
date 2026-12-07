"""In-world player runtime snapshot (hot overlays + durable fields)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Capability(StrEnum):
    AS2 = "as2"
    AS3 = "as3"


@dataclass(slots=True)
class PlayerRuntime:
    penguin_id: int
    nickname: str
    capability: Capability = Capability.AS3
    language: int = 1
    color: int = 1
    head: int = 0
    face: int = 0
    neck: int = 0
    body: int = 0
    hand: int = 0
    feet: int = 0
    flag: int = 0
    photo: int = 0
    x: int = 0
    y: int = 0
    frame: int = 0
    is_member: bool = False
    member_days: int = 0
    avatar: int = 0
    moderator: int = 0  # 2 = stealth, 3 = mascot
    ninja_rank: int = 0
    walking_puffle_type: int = 0
    walking_puffle_id: int = 0
    room_id: int | None = None
    muted: bool = False
    playing: bool = False
    waddling: bool = False
    inventory: set[int] = field(default_factory=set)

    @property
    def stealth(self) -> bool:
        return self.moderator == 2

    @property
    def mascot(self) -> bool:
        return self.moderator == 3

    def player_string(self) -> str:
        from timesio.protocol.adapters.as2 import as2_player_string
        from timesio.protocol.adapters.as3 import as3_player_string

        if self.capability is Capability.AS2:
            return as2_player_string(self)
        return as3_player_string(self)
