"""Mapper: Timeline ``coins`` ledger → Times.io ``coin_ledger`` + ``coin_balances``."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import CoinLedgerReason, MigrationEntity
from timesio.infra.models.economy import CoinBalance, CoinLedgerEntry
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_datetime, as_int

_SOURCE_SELECT = """
SELECT
  id,
  penguin_id,
  `transaction` AS delta,
  comment,
  time AS created_at
FROM coins
WHERE penguin_id IS NOT NULL
ORDER BY id
LIMIT :limit OFFSET :offset
""".strip()


class TargetCoinLedgerRow(BaseModel):
    """One Timeline coin transaction ready for ``coin_ledger`` + balance refresh."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    penguin_id: int = Field(ge=1)
    delta: int
    reason_code: str
    created_at: datetime | None = None
    source_comment: str | None = None

    @property
    def source_id(self) -> int:
        return self.id


def map_coin_reason(comment: object) -> CoinLedgerReason:
    """Map free-form Timeline ``comment`` text onto typed ``CoinLedgerReason``."""
    if comment is None:
        return CoinLedgerReason.OTHER
    if not isinstance(comment, str):
        raise MigrationError(
            MigrationFault.SOURCE_ROW_INVALID,
            "coins.comment must be str|None",
        )
    text = comment.strip().lower()
    if not text:
        return CoinLedgerReason.OTHER
    if any(token in text for token in ("game", "score", "settle", "waddle", "table")):
        return CoinLedgerReason.GAME_SETTLE
    if "refund" in text:
        return CoinLedgerReason.REFUND
    if any(token in text for token in ("buy", "bought", "purchase", "shop")):
        return CoinLedgerReason.PURCHASE
    if any(token in text for token in ("admin", "adjust", "moderator")):
        return CoinLedgerReason.ADMIN_ADJUST
    if any(token in text for token in ("starter", "register", "signup", "start grant")):
        return CoinLedgerReason.STARTER_GRANT
    if "puffle" in text and "adopt" in text:
        return CoinLedgerReason.PUFFLE_ADOPT
    if "puffle" in text and "dig" in text:
        return CoinLedgerReason.PUFFLE_DIG
    if "puffle" in text and "care item" in text:
        return CoinLedgerReason.PUFFLE_CARE_ITEM
    if "puffle" in text:
        return CoinLedgerReason.PUFFLE_CARE
    if "furniture" in text:
        return CoinLedgerReason.FURNITURE_BUY
    if "floor" in text:
        return CoinLedgerReason.FLOOR_BUY
    if "igloo" in text:
        return CoinLedgerReason.IGLOO_TYPE_BUY
    if "location" in text:
        return CoinLedgerReason.LOCATION_BUY
    if "postcard" in text or "mail" in text or "stamp fee" in text:
        return CoinLedgerReason.POSTAL_STAMP
    if "redeem" in text or "redemption" in text:
        return CoinLedgerReason.REDEMPTION
    if "quest" in text or "party" in text:
        return CoinLedgerReason.PARTY_QUEST
    return CoinLedgerReason.OTHER


class CoinsMapper:
    """Economy path: Timeline coins ledger → coin_ledger + cached coin_balances."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.COINS.value

    def map_row(self, source: dict[str, object]) -> TargetCoinLedgerRow:
        try:
            row_id = as_int(source["id"], field="id")
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
            delta_raw = source.get("delta", source.get("transaction"))
            delta = as_int(delta_raw, field="delta")
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"coins row missing required fields: {exc}",
            ) from exc
        comment = source.get("comment")
        reason = map_coin_reason(comment)
        comment_text: str | None
        if comment is None:
            comment_text = None
        elif isinstance(comment, str):
            cleaned = comment.strip()
            comment_text = cleaned or None
        else:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                "coins.comment must be str|None",
            )
        return TargetCoinLedgerRow(
            id=row_id,
            penguin_id=penguin_id,
            delta=delta,
            reason_code=reason.value,
            created_at=as_datetime(source.get("created_at"), field="created_at"),
            source_comment=comment_text,
        )

    async def fetch_batches(
        self,
        *,
        batch_size: int,
    ) -> AsyncIterator[Sequence[dict[str, object]]]:
        offset = 0
        while True:
            rows = await self._source.fetch_dicts(
                _SOURCE_SELECT,
                params={"limit": batch_size, "offset": offset},
            )
            if not rows:
                break
            yield rows
            if len(rows) < batch_size:
                break
            offset += batch_size

    async def apply_batch(self, rows: Sequence[TargetCoinLedgerRow]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "CoinsMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert_ledger_and_balances(session, rows)
            await session.commit()
            return written

    async def _upsert_ledger_and_balances(
        self,
        session: AsyncSession,
        rows: Sequence[TargetCoinLedgerRow],
    ) -> int:
        by_id: dict[int, TargetCoinLedgerRow] = {row.id: row for row in rows}
        values: list[dict[str, Any]] = []
        for row in by_id.values():
            payload: dict[str, Any] = {
                "id": row.id,
                "penguin_id": row.penguin_id,
                "delta": row.delta,
                "reason_code": row.reason_code,
            }
            if row.created_at is not None:
                payload["created_at"] = row.created_at
            values.append(payload)

        stmt = pg_insert(CoinLedgerEntry).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[CoinLedgerEntry.id],
            set_={
                "penguin_id": stmt.excluded.penguin_id,
                "delta": stmt.excluded.delta,
                "reason_code": stmt.excluded.reason_code,
                "created_at": stmt.excluded.created_at,
            },
        )
        await session.execute(stmt)

        penguin_ids = sorted({row.penguin_id for row in by_id.values()})
        for penguin_id in penguin_ids:
            total = await session.scalar(
                select(func.coalesce(func.sum(CoinLedgerEntry.delta), 0)).where(
                    CoinLedgerEntry.penguin_id == penguin_id
                )
            )
            balance = int(total or 0)
            bal_stmt = pg_insert(CoinBalance).values(
                penguin_id=penguin_id,
                balance=balance,
            )
            bal_stmt = bal_stmt.on_conflict_do_update(
                index_elements=[CoinBalance.penguin_id],
                set_={"balance": bal_stmt.excluded.balance},
            )
            await session.execute(bal_stmt)
        return len(values)

    def preview(self, mapped: TargetCoinLedgerRow) -> Mapping[str, object]:
        return {
            "id": mapped.id,
            "penguin_id": mapped.penguin_id,
            "delta": mapped.delta,
            "reason_code": mapped.reason_code,
            "has_created_at": mapped.created_at is not None,
            "has_comment": mapped.source_comment is not None,
        }
