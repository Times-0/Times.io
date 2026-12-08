"""AS2 player-string layout quirks (no domain logic)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from timesio.domain.player import PlayerRuntime

# AS2 clients expect a truncated walking-puffle tail; wire marker is a literal ``0``.
AS2_PUFFLE_TAIL_MARKER = "0"


def as2_player_string(player: PlayerRuntime) -> str:
    """Pipe-joined player string; AS2 truncates walking-puffle tail fields."""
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
            AS2_PUFFLE_TAIL_MARKER,
        ]
    )
