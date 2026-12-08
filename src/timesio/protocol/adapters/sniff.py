"""Login / world capability sniff (AS2 vs AS3 layout selection)."""

from __future__ import annotations

from timesio.enums import Capability


def sniff_capability(nickname: str) -> Capability:
    """World nick containing ``|`` ⇒ AS3 payload layout; else AS2.

    Matches the behavior-inventory cross-protocol sniff rule. Igloo ``j#jp``
    id quirks live in ``protocol.adapters.igloo``.
    """
    return Capability.AS3 if "|" in nickname else Capability.AS2
