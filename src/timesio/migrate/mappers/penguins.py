"""Proven sample mapper: Timeline ``penguins`` → Times.io identity + profile."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import MigrationEntity, ModeratorLevel
from timesio.infra.models.penguin import Penguin
from timesio.infra.models.profile import PenguinProfile
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.legacy import encode_legacy_md5
from timesio.migrate.source import MysqlSourcePort

_SOURCE_SELECT = """
SELECT
  id,
  username,
  password,
  swid,
  nickname,
  email,
  `create` AS created_at,
  moderator
FROM penguins
ORDER BY id
LIMIT :limit OFFSET :offset
""".strip()


class TargetPenguinAccount(BaseModel):
    """Mapped account ready for ``penguins`` + ``penguin_profiles`` insert."""

    model_config = ConfigDict(extra="forbid")

    id: int
    username: str = Field(min_length=1, max_length=32)
    password_hash: str
    swid: str = Field(min_length=1, max_length=40)
    email: str | None = None
    created_at: datetime | None = None
    nickname: str = Field(min_length=1, max_length=32)
    moderator: int = Field(default=0, ge=0)


def _as_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value
    raise MigrationError(
        MigrationFault.SOURCE_ROW_INVALID,
        f"created_at must be datetime|None, got {type(value)!r}",
    )


def _normalize_swid(raw: object, *, penguin_id: int) -> str:
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    # Timeline trigger normally fills SWID; generate a braced UUID if missing.
    return "{" + str(uuid4()) + "}"


def _normalize_email(raw: object) -> str | None:
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise MigrationError(MigrationFault.SOURCE_ROW_INVALID, "email must be str|None")
    cleaned = raw.strip()
    return cleaned or None


def _normalize_moderator(raw: object) -> int:
    if raw is None:
        return int(ModeratorLevel.NONE)
    if isinstance(raw, bool):
        return int(ModeratorLevel.MODERATOR if raw else ModeratorLevel.NONE)
    if isinstance(raw, int):
        return raw
    raise MigrationError(MigrationFault.SOURCE_ROW_INVALID, "moderator must be int|bool|None")


class PenguinMapper:
    """Core identity path: Timeline penguins → Times.io penguins + profiles."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.PENGUINS.value

    def map_row(self, source: dict[str, object]) -> TargetPenguinAccount:
        try:
            raw_id = source["id"]
            penguin_id = raw_id if isinstance(raw_id, int) else int(str(raw_id))
            username = str(source["username"]).strip()
            password = str(source["password"])
            nickname_raw = source.get("nickname")
            nickname = str(nickname_raw).strip() if nickname_raw is not None else username
        except (KeyError, TypeError, ValueError) as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"penguin row missing required fields: {exc}",
            ) from exc

        if not username:
            raise MigrationError(MigrationFault.SOURCE_ROW_INVALID, "username empty")
        if not nickname:
            nickname = username

        return TargetPenguinAccount(
            id=penguin_id,
            username=username[:32],
            password_hash=encode_legacy_md5(password),
            swid=_normalize_swid(source.get("swid"), penguin_id=penguin_id)[:40],
            email=_normalize_email(source.get("email")),
            created_at=_as_datetime(source.get("created_at")),
            nickname=nickname[:32],
            moderator=_normalize_moderator(source.get("moderator")),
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

    async def apply_batch(self, rows: Sequence[TargetPenguinAccount]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "PenguinMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert_accounts(session, rows)
            await session.commit()
            return written

    async def _upsert_accounts(
        self,
        session: AsyncSession,
        rows: Sequence[TargetPenguinAccount],
    ) -> int:
        """Idempotent upsert so dry-run→apply re-runs do not duplicate PKs."""
        penguin_values: list[dict[str, Any]] = []
        profile_values: list[dict[str, Any]] = []
        for row in rows:
            penguin_payload: dict[str, Any] = {
                "id": row.id,
                "username": row.username,
                "password_hash": row.password_hash,
                "swid": row.swid,
                "email": row.email,
            }
            if row.created_at is not None:
                penguin_payload["created_at"] = row.created_at
            penguin_values.append(penguin_payload)
            profile_values.append(
                {
                    "penguin_id": row.id,
                    "nickname": row.nickname,
                    "moderator": row.moderator,
                }
            )

        penguin_stmt = pg_insert(Penguin).values(penguin_values)
        penguin_stmt = penguin_stmt.on_conflict_do_update(
            index_elements=[Penguin.id],
            set_={
                "username": penguin_stmt.excluded.username,
                "password_hash": penguin_stmt.excluded.password_hash,
                "swid": penguin_stmt.excluded.swid,
                "email": penguin_stmt.excluded.email,
            },
        )
        await session.execute(penguin_stmt)

        profile_stmt = pg_insert(PenguinProfile).values(profile_values)
        profile_stmt = profile_stmt.on_conflict_do_update(
            index_elements=[PenguinProfile.penguin_id],
            set_={
                "nickname": profile_stmt.excluded.nickname,
                "moderator": profile_stmt.excluded.moderator,
            },
        )
        await session.execute(profile_stmt)
        return len(rows)

    def preview(self, mapped: TargetPenguinAccount) -> Mapping[str, object]:
        """Dry-run sample fields (never include full legacy digest in logs by default)."""
        return {
            "id": mapped.id,
            "username": mapped.username,
            "swid": mapped.swid,
            "email": mapped.email,
            "nickname": mapped.nickname,
            "moderator": mapped.moderator,
            "password_hash_kind": "legacy-md5",
            "has_created_at": mapped.created_at is not None,
        }

    async def existing_ids(self, ids: Sequence[int]) -> set[int]:
        """Helper for tests / future conflict reports."""
        if self._target is None or not ids:
            return set()
        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            result = await session.scalars(select(Penguin.id).where(Penguin.id.in_(list(ids))))
            return set(result.all())
