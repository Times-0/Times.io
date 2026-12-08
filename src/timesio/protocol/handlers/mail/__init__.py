"""Mail-category (`l#`) package — postcard start / list / send / read / delete.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Mail Handlers + MIT Houdini
``l#mst`` / ``l#mg`` / ``l#ms`` / ``l#mc`` / ``l#md`` / ``l#mdp``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.mail.router import mail_router


class SendMailBody(BaseModel):
    """``l#ms`` args: recipient penguin id + postcard template id."""

    model_config = ConfigDict(frozen=True)

    recipient_id: int = Field(ge=1)
    postcard_type_id: int = Field(ge=1)


class DeleteMailBody(BaseModel):
    """``l#md`` args: mailbox row id."""

    model_config = ConfigDict(frozen=True)

    mail_id: int = Field(ge=1)


class DeleteMailFromPlayerBody(BaseModel):
    """``l#mdp`` args: sender id (``0`` = system mail)."""

    model_config = ConfigDict(frozen=True)

    sender_id: int = Field(ge=0)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.mail.delete import (  # noqa: E402
    delete_mail,
    delete_mail_from_player,
)
from timesio.protocol.handlers.mail.list_mail import get_mail  # noqa: E402
from timesio.protocol.handlers.mail.read import mail_checked  # noqa: E402
from timesio.protocol.handlers.mail.send import send_mail  # noqa: E402
from timesio.protocol.handlers.mail.start import start_mail  # noqa: E402

__all__ = [
    "DeleteMailBody",
    "DeleteMailFromPlayerBody",
    "SendMailBody",
    "delete_mail",
    "delete_mail_from_player",
    "get_mail",
    "mail_checked",
    "mail_router",
    "send_mail",
    "start_mail",
]
