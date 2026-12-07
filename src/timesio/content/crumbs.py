"""Content-pack crumbs validated with Pydantic at the file/API boundary.

Catalogs stay files (or admin payloads), not the DB. Domain engines consume
these DTOs rather than raw dicts.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.room import RoomDefinition
from timesio.enums import RoomKind


class RoomCrumb(BaseModel):
    """One room entry from a crumbs JSON pack."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    internal_id: int
    ext_id: int
    name: str
    kind: RoomKind = RoomKind.PLACE
    max_users: int = Field(default=80, ge=1)
    member_only: bool = False
    required_item: int | None = None

    def to_definition(self) -> RoomDefinition:
        return RoomDefinition.model_validate(self.model_dump())


class RoomCatalog(BaseModel):
    """Top-level rooms crumb document."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rooms: tuple[RoomCrumb, ...] = ()

    def definitions(self) -> list[RoomDefinition]:
        return [room.to_definition() for room in self.rooms]
