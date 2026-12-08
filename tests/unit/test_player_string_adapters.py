"""AS2/AS3 player-string layout edges via ``PlayerRuntime.player_string()``."""

from __future__ import annotations

from timesio.domain.player import PlayerRuntime
from timesio.enums import Capability, ModeratorLevel
from timesio.protocol.adapters.as2 import AS2_PUFFLE_TAIL_MARKER, as2_player_string
from timesio.protocol.adapters.as3 import as3_player_string


def _sample(**kwargs: object) -> PlayerRuntime:
    defaults: dict[str, object] = {
        "penguin_id": 42,
        "nickname": "Dot",
        "language": 1,
        "color": 2,
        "head": 3,
        "face": 4,
        "neck": 5,
        "body": 6,
        "hand": 7,
        "feet": 8,
        "flag": 9,
        "photo": 10,
        "x": 11,
        "y": 12,
        "frame": 13,
        "is_member": True,
        "member_days": 14,
        "avatar": 15,
        "moderator": ModeratorLevel.MODERATOR,
        "ninja_rank": 16,
        "walking_puffle_type": 17,
        "walking_puffle_id": 18,
    }
    defaults.update(kwargs)
    return PlayerRuntime(**defaults)  # type: ignore[arg-type]


def test_as2_player_string_truncates_puffle_tail() -> None:
    player = _sample(capability=Capability.AS2)
    wire = as2_player_string(player)
    parts = wire.split("|")
    assert parts == [
        "42",
        "Dot",
        "1",
        "2",
        "3",
        "4",
        "5",
        "6",
        "7",
        "8",
        "9",
        "10",
        "11",
        "12",
        "13",
        "1",
        "14",
        "15",
        "1",
        AS2_PUFFLE_TAIL_MARKER,
    ]
    assert "16" not in parts  # ninja_rank omitted
    assert "17" not in parts
    assert "18" not in parts
    assert player.player_string() == wire


def test_as3_player_string_includes_ninja_and_puffle() -> None:
    player = _sample(capability=Capability.AS3)
    wire = as3_player_string(player)
    parts = wire.split("|")
    assert parts[-3:] == ["16", "17", "18"]
    assert parts[0:2] == ["42", "Dot"]
    assert len(parts) == 22
    assert player.player_string() == wire


def test_player_string_dispatches_by_capability() -> None:
    as2 = _sample(capability=Capability.AS2)
    as3 = _sample(capability=Capability.AS3)
    assert as2.player_string() != as3.player_string()
    assert as2.player_string().endswith(f"|{AS2_PUFFLE_TAIL_MARKER}")
    assert as3.player_string().endswith("|16|17|18")
