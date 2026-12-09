"""In-world player runtime snapshot (hot overlays + durable fields)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import Capability, ModeratorLevel


class PlayerRuntime(BaseModel):
    """In-memory player state loaded at world join (Pydantic boundary DTO).

    Validated on construction/assignment; encode/adapters stay pure functions.
    """

    model_config = ConfigDict(validate_assignment=True)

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
    moderator: ModeratorLevel = ModeratorLevel.NONE
    ninja_rank: int = 0
    walking_puffle_type: int = 0
    walking_puffle_id: int = 0
    room_id: int | None = None
    previous_room_internal_id: int | None = None
    muted: bool = False
    playing: bool = False
    waddling: bool = False
    table_id: int | None = None
    is_agent: bool = False
    open_toy_id: int | None = None
    jumping: bool = False
    inventory: set[int] = Field(default_factory=set)
    friend_ids: set[int] = Field(default_factory=set)

    @property
    def stealth(self) -> bool:
        return self.moderator == ModeratorLevel.STEALTH

    @property
    def mascot(self) -> bool:
        return self.moderator == ModeratorLevel.MASCOT

    def player_string(self) -> str:
        from timesio.protocol.adapters.as2 import as2_player_string
        from timesio.protocol.adapters.as3 import as3_player_string

        if self.capability is Capability.AS2:
            return as2_player_string(self)
        return as3_player_string(self)
