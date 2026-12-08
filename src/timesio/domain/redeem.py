"""Redemption codes + catalog / treasure-book cart domain."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.domain.economy import EconomyService
from timesio.domain.inventory import InventoryService
from timesio.enums import CoinLedgerReason, RedeemCodeType
from timesio.errors import DomainError, WireError
from timesio.infra.models.redeem import (
    PenguinRedemptionBook,
    PenguinRedemptionCode,
    RedemptionCode,
    RedemptionCodeItem,
)
from timesio.infra.postgres import PostgresPort

TREASURE_UNLOCK_COUNT = 3
CATALOG_WIRE_TYPE = "treasurebook"
REDEEM_SERVER_NAME = "timesio"


class RedeemError(DomainError):
    """Redemption failure with a wire mapping."""

    def __init__(self, message: str, *, wire: WireError) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class RedeemCodeDefinition:
    """One redemption code snapshot (awards + limits)."""

    id: int
    code: str
    type: RedeemCodeType = RedeemCodeType.STANDARD
    coins: int = 0
    item_ids: tuple[int, ...] = ()
    max_uses: int | None = None
    expires_at: datetime | None = None
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class JoinRedeemResult:
    """Outbound join-redeem payload pieces."""

    redeemed_book_ids: tuple[int, ...]
    server_name: str = REDEEM_SERVER_NAME
    is_member: bool = False


@dataclass(frozen=True, slots=True)
class StandardRedeemResult:
    """Immediate grant for a non-catalog code."""

    code_type: RedeemCodeType
    item_ids: tuple[int, ...]
    coins: int


@dataclass(frozen=True, slots=True)
class CatalogPreviewResult:
    """Treasure-book / CATALOG preview before cart selection."""

    unlock_count: int
    owned_item_ids: tuple[int, ...]
    catalog_redeem_count: int
    award_tokens: tuple[str, ...]
    code: str


@dataclass(frozen=True, slots=True)
class CatalogCartResult:
    """Finalized treasure-book cart grant."""

    item_ids: tuple[int, ...]
    coins: int


@dataclass(frozen=True, slots=True)
class _PendingCatalog:
    definition: RedeemCodeDefinition
    unlock_count: int


class RedeemStore(Protocol):
    """Persistence port for codes, awards, and redemption history."""

    async def get_code(self, code: str) -> RedeemCodeDefinition | None: ...

    async def register_code(self, definition: RedeemCodeDefinition) -> RedeemCodeDefinition: ...

    async def count_global_redemptions(self, code_id: int) -> int: ...

    async def has_redeemed(self, penguin_id: int, code_id: int) -> bool: ...

    async def mark_redeemed(self, penguin_id: int, code_id: int) -> None: ...

    async def list_redeemed_books(self, penguin_id: int) -> list[int]: ...

    async def count_catalog_redemptions(self, penguin_id: int) -> int: ...

    async def mark_book_redeemed(self, penguin_id: int, book_id: int) -> None: ...


def _ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _normalize_code(code: str) -> str:
    return code.strip().upper()


@dataclass
class MemoryRedeemStore:
    """Process-local redeem store for unit tests."""

    codes: dict[str, RedeemCodeDefinition] = field(default_factory=dict)
    by_id: dict[int, RedeemCodeDefinition] = field(default_factory=dict)
    redeemed: dict[int, set[int]] = field(default_factory=dict)
    books: dict[int, set[int]] = field(default_factory=dict)
    _next_id: int = 1

    async def get_code(self, code: str) -> RedeemCodeDefinition | None:
        return self.codes.get(_normalize_code(code))

    async def register_code(self, definition: RedeemCodeDefinition) -> RedeemCodeDefinition:
        code = _normalize_code(definition.code)
        row_id = definition.id if definition.id > 0 else self._next_id
        if definition.id <= 0:
            self._next_id += 1
        row = RedeemCodeDefinition(
            id=row_id,
            code=code,
            type=definition.type,
            coins=definition.coins,
            item_ids=tuple(definition.item_ids),
            max_uses=definition.max_uses,
            expires_at=definition.expires_at,
            is_active=definition.is_active,
        )
        self.codes[code] = row
        self.by_id[row_id] = row
        return row

    async def count_global_redemptions(self, code_id: int) -> int:
        return sum(1 for owned in self.redeemed.values() if code_id in owned)

    async def has_redeemed(self, penguin_id: int, code_id: int) -> bool:
        return code_id in self.redeemed.get(penguin_id, set())

    async def mark_redeemed(self, penguin_id: int, code_id: int) -> None:
        self.redeemed.setdefault(penguin_id, set()).add(code_id)

    async def list_redeemed_books(self, penguin_id: int) -> list[int]:
        return sorted(self.books.get(penguin_id, set()))

    async def count_catalog_redemptions(self, penguin_id: int) -> int:
        owned = self.redeemed.get(penguin_id, set())
        return sum(
            1
            for code_id in owned
            if (row := self.by_id.get(code_id)) is not None and row.type is RedeemCodeType.CATALOG
        )

    async def mark_book_redeemed(self, penguin_id: int, book_id: int) -> None:
        self.books.setdefault(penguin_id, set()).add(book_id)


@dataclass
class PostgresRedeemStore:
    """Postgres-backed redemption codes + history."""

    postgres: PostgresPort

    @staticmethod
    def _to_definition(
        row: RedemptionCode,
        item_ids: Sequence[int],
    ) -> RedeemCodeDefinition:
        try:
            code_type = RedeemCodeType(row.type_code)
        except ValueError:
            code_type = RedeemCodeType.STANDARD
        expires = None if row.expires_at is None else _ensure_aware(row.expires_at)
        return RedeemCodeDefinition(
            id=int(row.id),
            code=str(row.code),
            type=code_type,
            coins=int(row.coins),
            item_ids=tuple(int(i) for i in item_ids),
            max_uses=None if row.max_uses is None else int(row.max_uses),
            expires_at=expires,
            is_active=bool(row.is_active),
        )

    async def get_code(self, code: str) -> RedeemCodeDefinition | None:
        normalized = _normalize_code(code)
        async with self.postgres.session() as session:
            row = await session.scalar(
                select(RedemptionCode).where(func.upper(RedemptionCode.code) == normalized)
            )
            if row is None:
                return None
            items = await session.scalars(
                select(RedemptionCodeItem.item_id).where(RedemptionCodeItem.code_id == row.id)
            )
            return self._to_definition(row, list(items))

    async def register_code(self, definition: RedeemCodeDefinition) -> RedeemCodeDefinition:
        code = _normalize_code(definition.code)
        async with self.postgres.session() as session, session.begin():
            row = RedemptionCode(
                code=code,
                type_code=definition.type.value,
                coins=definition.coins,
                max_uses=definition.max_uses,
                expires_at=definition.expires_at,
                is_active=definition.is_active,
            )
            session.add(row)
            await session.flush()
            for item_id in definition.item_ids:
                session.add(RedemptionCodeItem(code_id=row.id, item_id=item_id))
            await session.flush()
            return self._to_definition(row, definition.item_ids)

    async def count_global_redemptions(self, code_id: int) -> int:
        async with self.postgres.session() as session:
            count = await session.scalar(
                select(func.count())
                .select_from(PenguinRedemptionCode)
                .where(PenguinRedemptionCode.code_id == code_id)
            )
            return int(count or 0)

    async def has_redeemed(self, penguin_id: int, code_id: int) -> bool:
        async with self.postgres.session() as session:
            row = await session.get(PenguinRedemptionCode, (penguin_id, code_id))
            return row is not None

    async def mark_redeemed(self, penguin_id: int, code_id: int) -> None:
        async with self.postgres.session() as session, session.begin():
            await session.execute(
                pg_insert(PenguinRedemptionCode)
                .values(penguin_id=penguin_id, code_id=code_id)
                .on_conflict_do_nothing()
            )

    async def list_redeemed_books(self, penguin_id: int) -> list[int]:
        async with self.postgres.session() as session:
            rows = await session.scalars(
                select(PenguinRedemptionBook.book_id)
                .where(PenguinRedemptionBook.penguin_id == penguin_id)
                .order_by(PenguinRedemptionBook.book_id)
            )
            return [int(book_id) for book_id in rows]

    async def count_catalog_redemptions(self, penguin_id: int) -> int:
        async with self.postgres.session() as session:
            count = await session.scalar(
                select(func.count())
                .select_from(PenguinRedemptionCode)
                .join(RedemptionCode, RedemptionCode.id == PenguinRedemptionCode.code_id)
                .where(
                    PenguinRedemptionCode.penguin_id == penguin_id,
                    RedemptionCode.type_code == RedeemCodeType.CATALOG.value,
                )
            )
            return int(count or 0)

    async def mark_book_redeemed(self, penguin_id: int, book_id: int) -> None:
        async with self.postgres.session() as session, session.begin():
            await session.execute(
                pg_insert(PenguinRedemptionBook)
                .values(penguin_id=penguin_id, book_id=book_id)
                .on_conflict_do_nothing()
            )


@dataclass
class RedeemService:
    """Domain façade: validate codes, grant awards, catalog cart."""

    store: RedeemStore = field(default_factory=MemoryRedeemStore)
    inventory: InventoryService | None = None
    economy: EconomyService | None = None
    _pending_catalog: dict[tuple[int, str], _PendingCatalog] = field(default_factory=dict)

    def bind_inventory(self, inventory: InventoryService | None) -> None:
        self.inventory = inventory

    def bind_economy(self, economy: EconomyService | None) -> None:
        self.economy = economy

    async def seed_codes(self, definitions: Sequence[RedeemCodeDefinition]) -> None:
        for definition in definitions:
            await self.store.register_code(definition)

    async def join(
        self,
        penguin_id: int,
        *,
        is_member: bool = False,
    ) -> JoinRedeemResult:
        books = await self.store.list_redeemed_books(penguin_id)
        return JoinRedeemResult(
            redeemed_book_ids=tuple(books),
            is_member=is_member,
        )

    async def redeem_code(
        self,
        penguin_id: int,
        raw_code: str,
        *,
        owned_item_ids: Mapping[int, object] | set[int] | None = None,
        now: datetime | None = None,
    ) -> StandardRedeemResult | CatalogPreviewResult:
        """Validate and either grant immediately or open a catalog cart preview."""
        definition = await self._require_code(raw_code)
        await self._assert_redeemable(penguin_id, definition, now=now)

        if definition.type is RedeemCodeType.CATALOG:
            return await self._preview_catalog(
                penguin_id,
                definition,
                owned_item_ids=owned_item_ids,
            )

        granted = await self._grant_items(penguin_id, definition.item_ids)
        coins = await self._credit_coins(penguin_id, definition.coins)
        await self.store.mark_redeemed(penguin_id, definition.id)
        return StandardRedeemResult(
            code_type=definition.type,
            item_ids=granted,
            coins=coins,
        )

    async def redeem_catalog_cart(
        self,
        penguin_id: int,
        raw_code: str,
        choices: Sequence[str],
    ) -> CatalogCartResult:
        """Finalize a pending CATALOG / treasure-book selection."""
        key = (penguin_id, _normalize_code(raw_code))
        pending = self._pending_catalog.pop(key, None)
        if pending is None:
            raise RedeemError("no pending catalog code", wire=WireError.REDEEM_CODE_INVALID)

        definition = pending.definition
        await self._assert_redeemable(penguin_id, definition)

        if len(choices) > pending.unlock_count:
            raise RedeemError("too many catalog choices", wire=WireError.REDEEM_CODE_INVALID)

        item_ids: list[int] = []
        coins = 0
        allowed = set(definition.item_ids)
        for choice in choices:
            token = choice.strip()
            if not token:
                continue
            if token.startswith("c") or token.startswith("C"):
                coins += 500
                continue
            if not token.isdigit():
                raise RedeemError(
                    f"invalid cart choice {token}",
                    wire=WireError.REDEEM_CODE_INVALID,
                )
            item_id = int(token)
            # Allow treasure picks from inventory catalog when code lists none.
            if (
                allowed
                and item_id not in allowed
                and self.inventory is not None
                and self.inventory.item(item_id) is None
            ):
                raise RedeemError(
                    f"item {item_id} not on catalog code",
                    wire=WireError.REDEEM_CODE_INVALID,
                )
            item_ids.append(item_id)

        granted = await self._grant_items(penguin_id, item_ids)
        credited = await self._credit_coins(penguin_id, coins)
        await self.store.mark_redeemed(penguin_id, definition.id)
        return CatalogCartResult(item_ids=granted, coins=credited)

    async def _preview_catalog(
        self,
        penguin_id: int,
        definition: RedeemCodeDefinition,
        *,
        owned_item_ids: Mapping[int, object] | set[int] | None,
    ) -> CatalogPreviewResult:
        owned: set[int]
        if owned_item_ids is None:
            owned = set()
            if self.inventory is not None:
                owned = set(await self.inventory.list_owned(penguin_id))
        elif isinstance(owned_item_ids, Mapping):
            owned = {int(k) for k in owned_item_ids}
        else:
            owned = {int(i) for i in owned_item_ids}

        bad_items = 0
        award_tokens: list[str] = []
        for item_id in definition.item_ids:
            allowed = item_id not in owned
            if not allowed:
                bad_items += 1
            # Still surface the award; grant happens on cart / or immediate add for listed.
            if self.inventory is not None and allowed:
                await self.inventory.store.add_owned(penguin_id, item_id)
                owned.add(item_id)
            award_tokens.append(f"item{item_id},{int(allowed)}")

        catalog_count = await self.store.count_catalog_redemptions(penguin_id)
        unlock = TREASURE_UNLOCK_COUNT + bad_items + (2 if catalog_count == 4 else 0)
        self._pending_catalog[(penguin_id, definition.code)] = _PendingCatalog(
            definition=definition,
            unlock_count=unlock,
        )
        return CatalogPreviewResult(
            unlock_count=unlock,
            owned_item_ids=tuple(sorted(owned)),
            catalog_redeem_count=catalog_count,
            award_tokens=tuple(award_tokens),
            code=definition.code,
        )

    async def _require_code(self, raw_code: str) -> RedeemCodeDefinition:
        definition = await self.store.get_code(raw_code)
        if definition is None or not definition.is_active:
            raise RedeemError("unknown redemption code", wire=WireError.REDEEM_CODE_INVALID)
        return definition

    async def _assert_redeemable(
        self,
        penguin_id: int,
        definition: RedeemCodeDefinition,
        *,
        now: datetime | None = None,
    ) -> None:
        if definition.expires_at is not None:
            when = _ensure_aware(now or datetime.now(UTC))
            if when >= _ensure_aware(definition.expires_at):
                raise RedeemError("redemption code expired", wire=WireError.REDEEM_CODE_EXPIRED)

        if await self.store.has_redeemed(penguin_id, definition.id):
            raise RedeemError("code already redeemed", wire=WireError.REDEEM_CODE_USED)

        if definition.max_uses is not None:
            used = await self.store.count_global_redemptions(definition.id)
            if used >= definition.max_uses:
                raise RedeemError("code uses exhausted", wire=WireError.REDEEM_CODE_USED)

    async def _grant_items(self, penguin_id: int, item_ids: Sequence[int]) -> tuple[int, ...]:
        if not item_ids:
            return ()
        if self.inventory is None:
            return tuple(item_ids)
        granted: list[int] = []
        for item_id in item_ids:
            # Catalog integration when present: skip inactive / unknown only if catalog loaded.
            if self.inventory.catalog:
                crumb = self.inventory.item(item_id)
                if crumb is None or not crumb.is_active:
                    continue
            added = await self.inventory.store.add_owned(penguin_id, item_id)
            if added:
                granted.append(item_id)
            elif item_id not in granted:
                # Already owned — still report as an award token for the client.
                granted.append(item_id)
        return tuple(granted)

    async def _credit_coins(self, penguin_id: int, amount: int) -> int:
        if amount <= 0 or self.economy is None:
            return max(amount, 0)
        entry = await self.economy.credit(
            penguin_id,
            amount,
            reason=CoinLedgerReason.REDEMPTION,
            push=True,
        )
        return entry.delta


__all__ = [
    "CATALOG_WIRE_TYPE",
    "REDEEM_SERVER_NAME",
    "TREASURE_UNLOCK_COUNT",
    "CatalogCartResult",
    "CatalogPreviewResult",
    "JoinRedeemResult",
    "MemoryRedeemStore",
    "PostgresRedeemStore",
    "RedeemCodeDefinition",
    "RedeemError",
    "RedeemService",
    "RedeemStore",
    "StandardRedeemResult",
]
