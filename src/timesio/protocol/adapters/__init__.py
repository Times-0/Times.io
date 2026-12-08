"""AS2 / AS3 thin adapters — wire layout only; domain stays shared."""

from timesio.protocol.adapters.as2 import as2_player_string
from timesio.protocol.adapters.as3 import as3_player_string
from timesio.protocol.adapters.sniff import sniff_capability

__all__ = ["as2_player_string", "as3_player_string", "sniff_capability"]
