"""Mail / postcard domain: start counts, list, send, mark-read, delete."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

from sqlalchemy import delete, func, select, update

from timesio.enums import MailSendStatus
from timesio.errors import DomainError, WireError
from timesio.infra.models.mail import PenguinMail
from timesio.infra.postgres import PostgresPort

DEFAULT_POSTCARD_COST = 10
MAILBOX_CAPACITY = 100
SYSTEM_SENDER_NICKNAME = "sys"


class MailError(DomainError):
    """Mail domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@runtime_checkable
class PostcardCatalogRow(Protocol):
    """Minimal postcard catalog shape for :class:`MailService`."""

    id: int
    cost: int
    is_active: bool


@dataclass(frozen=True, slots=True)
class PostcardCatalogEntry:
    """Local postcard template used by :class:`MailService`."""

    id: int
    cost: int = DEFAULT_POSTCARD_COST
    is_active: bool = True
    name: str = ""


@dataclass(frozen=True, slots=True)
class MailMessage:
    """One mailbox postcard instance."""

    id: int
    recipient_id: int
    sender_id: int | None
    postcard_type_id: int
    details: str
    sender_nickname: str
    sent_at: datetime
    opened: bool


@dataclass(frozen=True, slots=True)
class MailboxCounts:
    """Unread + total counts for ``StartMailPacket``."""

    unread: int
    total: int


@dataclass(frozen=True, slots=True)
class SendMailResult:
    """Outcome of a player→player postcard send."""

    status: MailSendStatus
    coins: int
    message: MailMessage | None = None
    cost: int = 0


class MailStore(Protocol):
    """Persistence port for mailbox rows (Postgres SoR)."""

    async def counts(self, recipient_id: int) -> MailboxCounts: ...

    async def list_mail(self, recipient_id: int) -> list[MailMessage]: ...

    async def create(
        self,
        *,
        recipient_id: int,
        sender_id: int | None,
        postcard_type_id: int,
        details: str,
        sender_nickname: str,
        sent_at: datetime | None = None,
    ) -> MailMessage: ...

    async def mark_all_opened(self, recipient_id: int) -> int: ...

    async def delete_one(self, recipient_id: int, mail_id: int) -> bool: ...

    async def delete_from_sender(
        self,
        recipient_id: int,
        sender_id: int | None,
    ) -> int: ...


@dataclass
class MemoryMailStore:
    """Process-local mailbox for unit tests and early scaffolding."""

    _rows: dict[int, MailMessage] = field(default_factory=dict)
    _next_id: int = 1

    async def counts(self, recipient_id: int) -> MailboxCounts:
        rows = [row for row in self._rows.values() if row.recipient_id == recipient_id]
        unread = sum(1 for row in rows if not row.opened)
        return MailboxCounts(unread=unread, total=len(rows))

    async def list_mail(self, recipient_id: int) -> list[MailMessage]:
        rows = [row for row in self._rows.values() if row.recipient_id == recipient_id]
        return sorted(rows, key=lambda row: row.sent_at, reverse=True)

    async def create(
        self,
        *,
        recipient_id: int,
        sender_id: int | None,
        postcard_type_id: int,
        details: str,
        sender_nickname: str,
        sent_at: datetime | None = None,
    ) -> MailMessage:
        mail_id = self._next_id
        self._next_id += 1
        message = MailMessage(
            id=mail_id,
            recipient_id=recipient_id,
            sender_id=sender_id,
            postcard_type_id=postcard_type_id,
            details=details,
            sender_nickname=sender_nickname,
            sent_at=sent_at or datetime.now(UTC),
            opened=False,
        )
        self._rows[mail_id] = message
        return message

    async def mark_all_opened(self, recipient_id: int) -> int:
        updated = 0
        for mail_id, row in list(self._rows.items()):
            if row.recipient_id != recipient_id or row.opened:
                continue
            self._rows[mail_id] = MailMessage(
                id=row.id,
                recipient_id=row.recipient_id,
                sender_id=row.sender_id,
                postcard_type_id=row.postcard_type_id,
                details=row.details,
                sender_nickname=row.sender_nickname,
                sent_at=row.sent_at,
                opened=True,
            )
            updated += 1
        return updated

    async def delete_one(self, recipient_id: int, mail_id: int) -> bool:
        row = self._rows.get(mail_id)
        if row is None or row.recipient_id != recipient_id:
            return False
        del self._rows[mail_id]
        return True

    async def delete_from_sender(
        self,
        recipient_id: int,
        sender_id: int | None,
    ) -> int:
        remove_ids = [
            mail_id
            for mail_id, row in self._rows.items()
            if row.recipient_id == recipient_id and row.sender_id == sender_id
        ]
        for mail_id in remove_ids:
            del self._rows[mail_id]
        return len(remove_ids)


@dataclass
class PostgresMailStore:
    """Postgres-backed ``penguin_mail`` + postcard catalog FK."""

    postgres: PostgresPort

    @staticmethod
    def _to_message(row: PenguinMail) -> MailMessage:
        return MailMessage(
            id=int(row.id),
            recipient_id=int(row.recipient_id),
            sender_id=None if row.sender_id is None else int(row.sender_id),
            postcard_type_id=int(row.postcard_type_id),
            details=str(row.details),
            sender_nickname=str(row.sender_nickname),
            sent_at=row.sent_at,
            opened=bool(row.opened),
        )

    async def counts(self, recipient_id: int) -> MailboxCounts:
        total_stmt = (
            select(func.count())
            .select_from(PenguinMail)
            .where(PenguinMail.recipient_id == recipient_id)
        )
        unread_stmt = (
            select(func.count())
            .select_from(PenguinMail)
            .where(
                PenguinMail.recipient_id == recipient_id,
                PenguinMail.opened.is_(False),
            )
        )
        async with self.postgres.session() as session:
            total = int(await session.scalar(total_stmt) or 0)
            unread = int(await session.scalar(unread_stmt) or 0)
        return MailboxCounts(unread=unread, total=total)

    async def list_mail(self, recipient_id: int) -> list[MailMessage]:
        stmt = (
            select(PenguinMail)
            .where(PenguinMail.recipient_id == recipient_id)
            .order_by(PenguinMail.sent_at.desc(), PenguinMail.id.desc())
        )
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [self._to_message(row) for row in rows]

    async def create(
        self,
        *,
        recipient_id: int,
        sender_id: int | None,
        postcard_type_id: int,
        details: str,
        sender_nickname: str,
        sent_at: datetime | None = None,
    ) -> MailMessage:
        async with self.postgres.session() as session, session.begin():
            row = PenguinMail(
                recipient_id=recipient_id,
                sender_id=sender_id,
                postcard_type_id=postcard_type_id,
                details=details,
                sender_nickname=sender_nickname,
                sent_at=sent_at or datetime.now(UTC),
                opened=False,
            )
            session.add(row)
            await session.flush()
            return self._to_message(row)

    async def mark_all_opened(self, recipient_id: int) -> int:
        stmt = (
            update(PenguinMail)
            .where(
                PenguinMail.recipient_id == recipient_id,
                PenguinMail.opened.is_(False),
            )
            .values(opened=True)
        )
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(stmt)
            return int(getattr(result, "rowcount", 0) or 0)

    async def delete_one(self, recipient_id: int, mail_id: int) -> bool:
        stmt = delete(PenguinMail).where(
            PenguinMail.id == mail_id,
            PenguinMail.recipient_id == recipient_id,
        )
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(stmt)
            return int(getattr(result, "rowcount", 0) or 0) > 0

    async def delete_from_sender(
        self,
        recipient_id: int,
        sender_id: int | None,
    ) -> int:
        clauses = [PenguinMail.recipient_id == recipient_id]
        if sender_id is None:
            clauses.append(PenguinMail.sender_id.is_(None))
        else:
            clauses.append(PenguinMail.sender_id == sender_id)
        stmt = delete(PenguinMail).where(*clauses)
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(stmt)
            return int(getattr(result, "rowcount", 0) or 0)


def _as_catalog_entry(row: PostcardCatalogRow) -> PostcardCatalogEntry:
    name = getattr(row, "name", "")
    return PostcardCatalogEntry(
        id=int(row.id),
        cost=int(row.cost),
        is_active=bool(row.is_active),
        name=str(name) if name is not None else "",
    )


@dataclass
class MailService:
    """Domain façade: postcard catalog + mailbox CRUD + send status codes."""

    store: MailStore = field(default_factory=MemoryMailStore)
    catalog: dict[int, PostcardCatalogEntry] = field(default_factory=dict)
    mailbox_capacity: int = MAILBOX_CAPACITY
    default_cost: int = DEFAULT_POSTCARD_COST

    def bind_catalog(
        self,
        postcards: Mapping[int, PostcardCatalogRow] | Sequence[PostcardCatalogRow],
    ) -> None:
        rows: Sequence[PostcardCatalogRow] = (
            tuple(postcards.values()) if isinstance(postcards, Mapping) else postcards
        )
        self.catalog = {
            entry.id: entry
            for entry in (_as_catalog_entry(row) for row in rows)
            if entry.is_active
        }

    def postcard(self, postcard_type_id: int) -> PostcardCatalogEntry | None:
        return self.catalog.get(postcard_type_id)

    async def start(self, recipient_id: int) -> MailboxCounts:
        return await self.store.counts(recipient_id)

    async def list_mail(self, recipient_id: int) -> list[MailMessage]:
        return await self.store.list_mail(recipient_id)

    async def mark_read(self, recipient_id: int) -> int:
        return await self.store.mark_all_opened(recipient_id)

    async def delete(self, recipient_id: int, mail_id: int) -> bool:
        return await self.store.delete_one(recipient_id, mail_id)

    async def delete_from_player(
        self,
        recipient_id: int,
        sender_id: int,
    ) -> MailboxCounts:
        """Delete all mail from ``sender_id`` (``0`` = system) and return new counts."""
        resolved = None if sender_id == 0 else sender_id
        await self.store.delete_from_sender(recipient_id, resolved)
        return await self.store.counts(recipient_id)

    async def send(
        self,
        *,
        sender_id: int,
        sender_nickname: str,
        recipient_id: int,
        postcard_type_id: int,
        details: str = "",
        coins: int,
        cost_override: int | None = None,
    ) -> SendMailResult:
        """Validate capacity/funds + create a postcard (caller may debit separately).

        Returns ``ms`` status without mutating the economy; ``cost`` is the stamp
        price for a successful send.
        """
        crumb = self.catalog.get(postcard_type_id)
        if crumb is None or not crumb.is_active:
            raise MailError(
                f"unknown postcard {postcard_type_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        cost = int(crumb.cost) if cost_override is None else int(cost_override)

        if coins < cost:
            return SendMailResult(
                status=MailSendStatus.INSUFFICIENT_FUNDS,
                coins=coins,
                cost=cost,
            )

        counts = await self.store.counts(recipient_id)
        if counts.total >= self.mailbox_capacity:
            return SendMailResult(
                status=MailSendStatus.MAILBOX_FULL,
                coins=coins,
                cost=cost,
            )

        message = await self.deliver(
            sender_id=sender_id,
            sender_nickname=sender_nickname,
            recipient_id=recipient_id,
            postcard_type_id=postcard_type_id,
            details=details,
        )
        return SendMailResult(
            status=MailSendStatus.OK,
            coins=coins - cost,
            message=message,
            cost=cost,
        )

    async def deliver(
        self,
        *,
        sender_id: int,
        sender_nickname: str,
        recipient_id: int,
        postcard_type_id: int,
        details: str = "",
    ) -> MailMessage:
        """Create a player postcard after the caller validated catalog / capacity / pay."""
        crumb = self.catalog.get(postcard_type_id)
        if crumb is None or not crumb.is_active:
            raise MailError(
                f"unknown postcard {postcard_type_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        return await self.store.create(
            recipient_id=recipient_id,
            sender_id=sender_id,
            postcard_type_id=postcard_type_id,
            details=details,
            sender_nickname=sender_nickname,
        )

    async def send_system(
        self,
        *,
        recipient_id: int,
        postcard_type_id: int,
        details: str = "",
        sender_nickname: str = SYSTEM_SENDER_NICKNAME,
    ) -> MailMessage:
        """System postcard (no stamp charge)."""
        return await self.store.create(
            recipient_id=recipient_id,
            sender_id=None,
            postcard_type_id=postcard_type_id,
            details=details,
            sender_nickname=sender_nickname,
        )


__all__ = [
    "DEFAULT_POSTCARD_COST",
    "MAILBOX_CAPACITY",
    "SYSTEM_SENDER_NICKNAME",
    "MailError",
    "MailMessage",
    "MailService",
    "MailStore",
    "MailboxCounts",
    "MemoryMailStore",
    "PostcardCatalogEntry",
    "PostcardCatalogRow",
    "PostgresMailStore",
    "SendMailResult",
]
