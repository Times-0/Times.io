"""Shared Houdini ``zo`` stamp end-screen fields for solo arcade titles."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class GameEndStampInfo(BaseModel):
    """Houdini ``zo`` stamp end-screen fields after coins.

    Wire: ``%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%``
    """

    model_config = ConfigDict(frozen=True)

    recent_stamp_ids: str = ""
    stamps_collected: int = Field(default=0, ge=0)
    stamps_total: int = Field(default=0, ge=0)
    total_stamps: int = Field(default=0, ge=0)

    def as_parts(self) -> tuple[str, int, int, int]:
        return (
            self.recent_stamp_ids,
            self.stamps_collected,
            self.stamps_total,
            self.total_stamps,
        )


__all__ = ["GameEndStampInfo"]
