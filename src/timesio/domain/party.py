"""Party-event cookie + quest progress (AS2/AS3 party UI state).

Clean-room: MIT Houdini ``party#partycookie`` / ``msgviewed`` / ``qcmsgviewed`` /
``qtaskcomplete`` / ``qtupdate`` contracts (not Timeline GPL). Party rooms still
use ``j#jr``; this service owns the per-penguin event cookie hot state.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.economy import EconomyService
from timesio.domain.session import Session
from timesio.enums import CoinLedgerReason, RedisKeyPrefix
from timesio.errors import DomainError, WireError
from timesio.infra.redis import RedisPort
from timesio.protocol.packets import PartyCookiePacket, PartyQuestUpdatePacket, WireEncodable

MSG_VIEWED_LEN = 10
COMMUNICATOR_MSG_LEN = 5
QUEST_TASK_LEN = 10
QUEST_COIN_CAP = 10
QUEST_UPDATE_COOLDOWN_SECONDS = 5.0


class PartyError(DomainError):
    """Party-cookie domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


class PartyCookie(BaseModel):
    """Client party-event cookie (messages viewed + quest task bits)."""

    model_config = ConfigDict(frozen=True)

    msg_viewed: tuple[int, ...] = Field(
        default_factory=lambda: tuple(0 for _ in range(MSG_VIEWED_LEN))
    )
    communicator_msg: tuple[int, ...] = Field(
        default_factory=lambda: tuple(0 for _ in range(COMMUNICATOR_MSG_LEN))
    )
    quest_task_status: tuple[int, ...] = Field(
        default_factory=lambda: tuple(0 for _ in range(QUEST_TASK_LEN))
    )

    def wire_json(self) -> str:
        """Compact JSON matching Houdini ``DefaultPartyCookie`` key names."""
        payload = {
            "msgViewedArray": list(self.msg_viewed),
            "communicatorMsgArray": list(self.communicator_msg),
            "questTaskStatus": list(self.quest_task_status),
        }
        return json.dumps(payload, separators=(",", ":"))

    @classmethod
    def default(cls) -> PartyCookie:
        return cls()

    @classmethod
    def from_wire_json(cls, raw: str) -> PartyCookie:
        data = json.loads(raw)
        return cls(
            msg_viewed=_normalize_bits(data.get("msgViewedArray"), MSG_VIEWED_LEN),
            communicator_msg=_normalize_bits(
                data.get("communicatorMsgArray"), COMMUNICATOR_MSG_LEN
            ),
            quest_task_status=_normalize_bits(
                data.get("questTaskStatus"), QUEST_TASK_LEN
            ),
        )


def _normalize_bits(value: object, length: int) -> tuple[int, ...]:
    if not isinstance(value, list):
        return tuple(0 for _ in range(length))
    bits: list[int] = []
    for index in range(length):
        if index < len(value):
            bits.append(1 if int(value[index]) else 0)
        else:
            bits.append(0)
    return tuple(bits)


def _set_bit(bits: tuple[int, ...], index: int) -> tuple[int, ...]:
    if index < 0 or index >= len(bits):
        raise PartyError(f"party bit index out of range: {index}")
    if bits[index] == 1:
        return bits
    mutable = list(bits)
    mutable[index] = 1
    return tuple(mutable)


class PartyStore(Protocol):
    """Hot-plane persistence for party cookies (Redis or memory)."""

    async def get(self, penguin_id: int) -> PartyCookie | None: ...

    async def put(self, penguin_id: int, cookie: PartyCookie) -> None: ...


@dataclass
class MemoryPartyStore:
    """Process-local party cookies for unit tests / local worlds."""

    cookies: dict[int, PartyCookie] = field(default_factory=dict)

    async def get(self, penguin_id: int) -> PartyCookie | None:
        return self.cookies.get(penguin_id)

    async def put(self, penguin_id: int, cookie: PartyCookie) -> None:
        self.cookies[penguin_id] = cookie


@dataclass
class RedisPartyStore:
    """Redis hash ``partycookie`` → penguin id → JSON cookie (Houdini-shaped)."""

    redis: RedisPort
    key: str = RedisKeyPrefix.PARTY_COOKIE.value

    async def get(self, penguin_id: int) -> PartyCookie | None:
        raw = await self.redis.hget(self.key, str(penguin_id))
        if raw is None:
            return None
        text = raw.decode() if isinstance(raw, bytes) else str(raw)
        return PartyCookie.from_wire_json(text)

    async def put(self, penguin_id: int, cookie: PartyCookie) -> None:
        await self.redis.hset(self.key, mapping={str(penguin_id): cookie.wire_json()})


@dataclass(slots=True, frozen=True)
class PartyCookieResult:
    cookie: PartyCookie
    messages: list[WireEncodable]


@dataclass(slots=True, frozen=True)
class PartyQuestUpdateResult:
    coins: int
    credited: int
    messages: list[WireEncodable]


class PartyService:
    """Typed party cookie / quest façade for the world engine."""

    def __init__(
        self,
        store: PartyStore | None = None,
        *,
        economy: EconomyService | None = None,
        quest_coin_cap: int = QUEST_COIN_CAP,
        quest_cooldown_seconds: float = QUEST_UPDATE_COOLDOWN_SECONDS,
    ) -> None:
        self.store: PartyStore = store if store is not None else MemoryPartyStore()
        self.economy = economy
        self.quest_coin_cap = quest_coin_cap
        self.quest_cooldown_seconds = quest_cooldown_seconds
        self._last_quest_update: dict[int, float] = {}

    def bind_economy(self, economy: EconomyService | None) -> None:
        self.economy = economy

    async def ensure_cookie(self, penguin_id: int) -> PartyCookie:
        existing = await self.store.get(penguin_id)
        if existing is not None:
            return existing
        cookie = PartyCookie.default()
        await self.store.put(penguin_id, cookie)
        return cookie

    async def get_cookie(self, session: Session) -> PartyCookieResult:
        player = session.player
        if player is None:
            raise RuntimeError("get_cookie requires a bound player")
        cookie = await self.ensure_cookie(player.penguin_id)
        packet = PartyCookiePacket(cookie_json=cookie.wire_json(), room_id=_room_id(session))
        await session.write(packet)
        return PartyCookieResult(cookie=cookie, messages=[packet])

    async def mark_message_viewed(self, session: Session, message_index: int) -> PartyCookie:
        return await self._mark_bit(session, "msg_viewed", message_index)

    async def mark_communicator_message_viewed(
        self,
        session: Session,
        message_index: int,
    ) -> PartyCookie:
        return await self._mark_bit(session, "communicator_msg", message_index)

    async def complete_quest_task(self, session: Session, task_index: int) -> PartyCookie:
        return await self._mark_bit(session, "quest_task_status", task_index)

    async def _mark_bit(
        self,
        session: Session,
        field_name: str,
        index: int,
    ) -> PartyCookie:
        player = session.player
        if player is None:
            raise RuntimeError("party cookie mutation requires a bound player")
        cookie = await self.ensure_cookie(player.penguin_id)
        current = getattr(cookie, field_name)
        assert isinstance(current, tuple)
        updated_bits = _set_bit(current, index)
        updated = cookie.model_copy(update={field_name: updated_bits})
        await self.store.put(player.penguin_id, updated)
        return updated

    async def quest_update(
        self,
        session: Session,
        coins: int,
    ) -> PartyQuestUpdateResult | PartyError:
        """Cap quest coin grants, credit ledger, reply with ``qtupdate`` balance."""
        player = session.player
        if player is None:
            raise RuntimeError("quest_update requires a bound player")
        if self.economy is None:
            return PartyError("economy not bound")

        await self.ensure_cookie(player.penguin_id)

        now = time.monotonic()
        last = self._last_quest_update.get(player.penguin_id)
        if last is not None and (now - last) < self.quest_cooldown_seconds:
            return PartyError("party quest update cooldown", wire=WireError.BUSY)
        self._last_quest_update[player.penguin_id] = now

        credited = max(0, min(int(coins), self.quest_coin_cap))
        if credited > 0:
            entry = await self.economy.credit(
                player.penguin_id,
                credited,
                reason=CoinLedgerReason.PARTY_QUEST,
                push=False,
            )
            balance = entry.balance_after
        else:
            balance = await self.economy.balance(player.penguin_id)

        packet = PartyQuestUpdatePacket(coins=balance, room_id=_room_id(session))
        await session.write(packet)
        return PartyQuestUpdateResult(
            coins=balance,
            credited=credited,
            messages=[packet],
        )


def _room_id(session: Session) -> int:
    player = session.player
    if player is None or player.room_id is None:
        return -1
    return player.room_id


__all__ = [
    "COMMUNICATOR_MSG_LEN",
    "MSG_VIEWED_LEN",
    "QUEST_COIN_CAP",
    "QUEST_TASK_LEN",
    "QUEST_UPDATE_COOLDOWN_SECONDS",
    "MemoryPartyStore",
    "PartyCookie",
    "PartyCookieResult",
    "PartyError",
    "PartyQuestUpdateResult",
    "PartyService",
    "PartyStore",
    "RedisPartyStore",
]
