"""Auth / player SoR ports (Postgres implementation + in-memory test double)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from timesio.enums import BanReasonCode, Capability, ModeratorLevel
from timesio.infra.models import Ban, Membership, Penguin, PenguinProfile
from timesio.infra.postgres import PostgresPort
from timesio.moderation import BanRecord


class PenguinAuthRow(BaseModel):
    """Identity row needed for credential login (no profile fields)."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int
    username: str
    password_hash: str
    swid: str
    email: str | None = None
    bans: tuple[BanRecord, ...] = ()


class ProfileSnapshot(BaseModel):
    """Profile + membership snapshot for ``PlayerRuntime`` construction."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int
    nickname: str
    language: int = 1
    color: int = 1
    head: int = 0
    face: int = 0
    neck: int = 0
    body: int = 0
    hand: int = 0
    feet: int = 0
    flag: int = 0
    photo: int = 0
    avatar: int = 0
    moderator: ModeratorLevel = ModeratorLevel.NONE
    is_member: bool = False
    member_days: int = 0


class AuthRepository(Protocol):
    async def get_by_username(self, username: str) -> PenguinAuthRow | None: ...

    async def get_profile(self, penguin_id: int) -> ProfileSnapshot | None: ...

    async def active_ban(self, penguin_id: int) -> BanRecord | None: ...


@dataclass
class PostgresAuthRepository:
    """SQLAlchemy async implementation over 3NF tables."""

    postgres: PostgresPort

    async def get_by_username(self, username: str) -> PenguinAuthRow | None:
        async with self.postgres.session() as session:
            if session is None:
                return None
            result = await session.execute(
                select(Penguin)
                .where(func.lower(Penguin.username) == username.lower())
                .options(selectinload(Penguin.bans))
            )
            penguin = result.scalar_one_or_none()
            if penguin is None:
                return None
            return PenguinAuthRow(
                penguin_id=penguin.id,
                username=penguin.username,
                password_hash=penguin.password_hash,
                swid=penguin.swid,
                email=penguin.email,
                bans=tuple(_ban_records(list(penguin.bans or []))),
            )

    async def get_profile(self, penguin_id: int) -> ProfileSnapshot | None:
        async with self.postgres.session() as session:
            if session is None:
                return None
            result = await session.execute(
                select(Penguin)
                .where(Penguin.id == penguin_id)
                .options(
                    selectinload(Penguin.profile),
                    selectinload(Penguin.memberships),
                )
            )
            penguin = result.scalar_one_or_none()
            if penguin is None or penguin.profile is None:
                return None
            return profile_snapshot_from_orm(
                penguin.profile,
                memberships=list(penguin.memberships or []),
            )

    async def active_ban(self, penguin_id: int) -> BanRecord | None:
        async with self.postgres.session() as session:
            if session is None:
                return None
            result = await session.execute(
                select(Ban).where(Ban.penguin_id == penguin_id).where(Ban.revoked_at.is_(None))
            )
            return _first_active(_ban_records(list(result.scalars().all())))


@dataclass
class MemoryAuthRepository:
    """Process-local auth SoR for unit tests (no Postgres)."""

    by_username: dict[str, PenguinAuthRow] = field(default_factory=dict)
    profiles: dict[int, ProfileSnapshot] = field(default_factory=dict)
    bans: dict[int, list[BanRecord]] = field(default_factory=dict)

    async def get_by_username(self, username: str) -> PenguinAuthRow | None:
        row = self.by_username.get(username.lower())
        if row is None:
            return None
        extra = tuple(self.bans.get(row.penguin_id, []))
        if not extra:
            return row
        return row.model_copy(update={"bans": row.bans + extra})

    async def get_profile(self, penguin_id: int) -> ProfileSnapshot | None:
        return self.profiles.get(penguin_id)

    async def active_ban(self, penguin_id: int) -> BanRecord | None:
        row = self.by_username_by_id(penguin_id)
        combined = list(row.bans if row is not None else ()) + list(self.bans.get(penguin_id, []))
        return _first_active(combined)

    def by_username_by_id(self, penguin_id: int) -> PenguinAuthRow | None:
        for row in self.by_username.values():
            if row.penguin_id == penguin_id:
                return row
        return None

    def put(
        self,
        *,
        penguin_id: int,
        username: str,
        password_hash: str,
        swid: str,
        nickname: str,
        email: str | None = None,
        capability_hint: Capability = Capability.AS3,
        moderator: ModeratorLevel = ModeratorLevel.NONE,
        is_member: bool = False,
        member_days: int = 0,
        bans: list[BanRecord] | None = None,
    ) -> None:
        del capability_hint  # stored on confirm, not profile
        self.by_username[username.lower()] = PenguinAuthRow(
            penguin_id=penguin_id,
            username=username,
            password_hash=password_hash,
            swid=swid,
            email=email,
            bans=tuple(bans or ()),
        )
        self.profiles[penguin_id] = ProfileSnapshot(
            penguin_id=penguin_id,
            nickname=nickname,
            moderator=moderator,
            is_member=is_member,
            member_days=member_days,
        )


def profile_snapshot_from_orm(
    profile: PenguinProfile,
    *,
    memberships: list[Membership],
    now: datetime | None = None,
) -> ProfileSnapshot:
    from timesio.auth.player_load import membership_flags

    current = now if now is not None else datetime.now(UTC)
    is_member, member_days = membership_flags(memberships, now=current)
    try:
        moderator = ModeratorLevel(profile.moderator)
    except ValueError:
        moderator = ModeratorLevel.NONE
    return ProfileSnapshot(
        penguin_id=profile.penguin_id,
        nickname=profile.nickname,
        language=profile.language,
        color=profile.color,
        head=profile.head,
        face=profile.face,
        neck=profile.neck,
        body=profile.body,
        hand=profile.hand,
        feet=profile.feet,
        flag=profile.flag,
        photo=profile.photo,
        avatar=profile.avatar,
        moderator=moderator,
        is_member=is_member,
        member_days=member_days,
    )


def _ban_records(bans: list[Ban] | list[BanRecord]) -> list[BanRecord]:
    out: list[BanRecord] = []
    for ban in bans:
        if isinstance(ban, BanRecord):
            out.append(ban)
            continue
        out.append(
            BanRecord(
                penguin_id=ban.penguin_id,
                reason=BanReasonCode(ban.reason_code),
                starts_at=ban.starts_at,
                ends_at=ban.ends_at,
                issued_by_id=ban.issued_by_id,
                notes=ban.notes,
                revoked_at=ban.revoked_at,
            )
        )
    return out


def _first_active(bans: list[BanRecord]) -> BanRecord | None:
    for ban in bans:
        if ban.is_active():
            return ban
    return None
