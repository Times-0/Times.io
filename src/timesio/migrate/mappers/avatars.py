"""Mapper: Timeline ``avatars`` → Times.io ``penguin_profiles`` outfit slots."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import MigrationEntity
from timesio.infra.models.profile import PenguinProfile
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_int

# Outfit lives on profiles (3NF current-wear); ``pin`` → Times.io ``flag``.
_SOURCE_SELECT = """
SELECT
  a.penguin_id,
  a.avatar,
  a.head,
  a.face,
  a.neck,
  a.feet,
  a.hand,
  a.body,
  a.photo,
  a.pin AS flag,
  a.color,
  a.language,
  p.nickname
FROM avatars a
INNER JOIN penguins p ON p.id = a.penguin_id
WHERE a.penguin_id IS NOT NULL
ORDER BY a.penguin_id
LIMIT :limit OFFSET :offset
""".strip()

_OUTFIT_FIELDS = (
    "avatar",
    "head",
    "face",
    "neck",
    "feet",
    "hand",
    "body",
    "photo",
    "flag",
    "color",
    "language",
)


class TargetAvatarProfile(BaseModel):
    """Outfit + language merge payload for ``penguin_profiles``."""

    model_config = ConfigDict(extra="forbid")

    penguin_id: int = Field(ge=1)
    nickname: str = Field(min_length=1, max_length=32)
    avatar: int = Field(default=0, ge=0)
    head: int = Field(default=0, ge=0)
    face: int = Field(default=0, ge=0)
    neck: int = Field(default=0, ge=0)
    feet: int = Field(default=0, ge=0)
    hand: int = Field(default=0, ge=0)
    body: int = Field(default=0, ge=0)
    photo: int = Field(default=0, ge=0)
    flag: int = Field(default=0, ge=0)
    color: int = Field(default=1, ge=0)
    language: int = Field(default=1, ge=0)

    @property
    def source_id(self) -> int:
        return self.penguin_id


def _slot(source: dict[str, object], field: str, *, default: int) -> int:
    raw = source.get(field, default)
    if raw is None:
        return default
    value = as_int(raw, field=field)
    if value < 0:
        raise MigrationError(
            MigrationFault.SOURCE_ROW_INVALID,
            f"{field} must be >= 0",
        )
    return value


class AvatarsMapper:
    """Equipped outfit: Timeline avatars → Times.io penguin_profiles slots."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.AVATARS.value

    def map_row(self, source: dict[str, object]) -> TargetAvatarProfile:
        try:
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"avatar row missing required fields: {exc}",
            ) from exc
        nickname_raw = source.get("nickname")
        if nickname_raw is None or not str(nickname_raw).strip():
            nickname = f"penguin-{penguin_id}"
        else:
            nickname = str(nickname_raw).strip()[:32]
        return TargetAvatarProfile(
            penguin_id=penguin_id,
            nickname=nickname,
            avatar=_slot(source, "avatar", default=0),
            head=_slot(source, "head", default=0),
            face=_slot(source, "face", default=0),
            neck=_slot(source, "neck", default=0),
            feet=_slot(source, "feet", default=0),
            hand=_slot(source, "hand", default=0),
            body=_slot(source, "body", default=0),
            photo=_slot(source, "photo", default=0),
            flag=_slot(source, "flag", default=0),
            color=_slot(source, "color", default=1),
            language=_slot(source, "language", default=1),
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

    async def apply_batch(self, rows: Sequence[TargetAvatarProfile]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "AvatarsMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert(session, rows)
            await session.commit()
            return written

    async def _upsert(
        self,
        session: AsyncSession,
        rows: Sequence[TargetAvatarProfile],
    ) -> int:
        by_id: dict[int, TargetAvatarProfile] = {row.penguin_id: row for row in rows}
        values: list[dict[str, Any]] = []
        for row in by_id.values():
            values.append(
                {
                    "penguin_id": row.penguin_id,
                    "nickname": row.nickname,
                    "avatar": row.avatar,
                    "head": row.head,
                    "face": row.face,
                    "neck": row.neck,
                    "feet": row.feet,
                    "hand": row.hand,
                    "body": row.body,
                    "photo": row.photo,
                    "flag": row.flag,
                    "color": row.color,
                    "language": row.language,
                }
            )
        stmt = pg_insert(PenguinProfile).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[PenguinProfile.penguin_id],
            set_={field: getattr(stmt.excluded, field) for field in _OUTFIT_FIELDS},
        )
        await session.execute(stmt)
        return len(values)

    def preview(self, mapped: TargetAvatarProfile) -> Mapping[str, object]:
        return {
            "penguin_id": mapped.penguin_id,
            "color": mapped.color,
            "head": mapped.head,
            "face": mapped.face,
            "body": mapped.body,
            "flag": mapped.flag,
            "avatar": mapped.avatar,
            "language": mapped.language,
        }
