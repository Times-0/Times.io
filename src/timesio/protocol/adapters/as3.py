"""AS3 player-string layout quirks (no domain logic)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from timesio.domain.player import PlayerRuntime


def as3_player_string(player: PlayerRuntime) -> str:
    """Pipe-joined player string including walking-puffle tail fields."""
    return "|".join(
        [
            str(player.penguin_id),
            player.nickname,
            str(player.language),
            str(player.color),
            str(player.head),
            str(player.face),
            str(player.neck),
            str(player.body),
            str(player.hand),
            str(player.feet),
            str(player.flag),
            str(player.photo),
            str(player.x),
            str(player.y),
            str(player.frame),
            str(int(player.is_member)),
            str(player.member_days),
            str(player.avatar),
            str(int(player.moderator)),
            str(player.ninja_rank),
            str(player.walking_puffle_type),
            str(player.walking_puffle_id),
        ]
    )
