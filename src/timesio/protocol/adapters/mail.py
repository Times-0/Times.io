"""Mail / postcard wire layout helpers (AS2 + AS3 share layouts)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime

from timesio.domain.mail import MailMessage


def mail_sent_timestamp(sent_at: datetime) -> int:
    """Unix seconds for postcard wire fields."""
    return int(sent_at.timestamp())


def mail_row_token(message: MailMessage) -> str:
    """One ``mg`` / list row: ``name|sender|type|details|ts|id|opened``."""
    sender_id = 0 if message.sender_id is None else int(message.sender_id)
    return "|".join(
        (
            message.sender_nickname,
            str(sender_id),
            str(int(message.postcard_type_id)),
            message.details,
            str(mail_sent_timestamp(message.sent_at)),
            str(int(message.id)),
            str(int(message.opened)),
        )
    )


def mail_row_tokens(messages: Iterable[MailMessage]) -> tuple[str, ...]:
    """Ordered mailbox rows for ``GetMailPacket``."""
    return tuple(mail_row_token(message) for message in messages)


def parse_positive_id(args: Sequence[str], *, index: int = 0) -> int | None:
    """Parse a positive integer XT arg (recipient / postcard / mail id)."""
    if index >= len(args):
        return None
    token = args[index].strip()
    if not token or not token.isdigit():
        return None
    value = int(token)
    return value if value >= 1 else None


def parse_non_negative_id(args: Sequence[str], *, index: int = 0) -> int | None:
    """Parse a non-negative integer XT arg (``0`` allowed for system sender)."""
    if index >= len(args):
        return None
    token = args[index].strip()
    if not token or not token.isdigit():
        return None
    return int(token)


__all__ = [
    "mail_row_token",
    "mail_row_tokens",
    "mail_sent_timestamp",
    "parse_non_negative_id",
    "parse_positive_id",
]
