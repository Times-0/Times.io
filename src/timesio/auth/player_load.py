"""Load ``PlayerRuntime`` from SoR profile snapshots (no fabricated nicknames)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from timesio.auth.repository import AuthRepository, ProfileSnapshot
from timesio.domain.player import PlayerRuntime
from timesio.enums import Capability
from timesio.infra.models import Membership
from timesio.moderation import BanRecord


@dataclass
class PlayerLoader:
    """Profile-backed runtime loader via :class:`AuthRepository`."""

    repo: AuthRepository

    async def load_runtime(
        self,
        penguin_id: int,
        *,
        capability: Capability,
    ) -> PlayerRuntime | None:
        snapshot = await self.repo.get_profile(penguin_id)
        if snapshot is None:
            return None
        return runtime_from_snapshot(snapshot, capability=capability)

    async def active_ban(self, penguin_id: int) -> BanRecord | None:
        return await self.repo.active_ban(penguin_id)


def runtime_from_snapshot(
    snapshot: ProfileSnapshot,
    *,
    capability: Capability,
) -> PlayerRuntime:
    return PlayerRuntime(
        penguin_id=snapshot.penguin_id,
        nickname=snapshot.nickname,
        capability=capability,
        language=snapshot.language,
        color=snapshot.color,
        head=snapshot.head,
        face=snapshot.face,
        neck=snapshot.neck,
        body=snapshot.body,
        hand=snapshot.hand,
        feet=snapshot.feet,
        flag=snapshot.flag,
        photo=snapshot.photo,
        avatar=snapshot.avatar,
        moderator=snapshot.moderator,
        is_member=snapshot.is_member,
        member_days=snapshot.member_days,
    )


def membership_flags(
    memberships: list[Membership],
    *,
    now: datetime,
) -> tuple[bool, int]:
    """Return ``(is_member, member_days)`` from active membership windows."""
    active = [m for m in memberships if m.is_active(now=now)]
    if not active:
        return False, 0
    days = 0
    for membership in active:
        if membership.ends_at is None:
            days = max(days, 3650)
            continue
        ends = membership.ends_at
        if ends.tzinfo is None:
            ends = ends.replace(tzinfo=UTC)
        remaining = ends - now
        days = max(days, max(0, remaining.days))
    return True, days
