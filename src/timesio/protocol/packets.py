"""OOP XT outbound packet types — encode via ``.encode()``, never domain f-strings."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.enums import (
    Capability,
    IglooPlaceType,
    MailSendStatus,
    ModeratorLevel,
    SettingAction,
    XtAction,
    XtCategory,
)
from timesio.errors import WireError
from timesio.protocol.codec import encode_xt_parts


@runtime_checkable
class WireEncodable(Protocol):
    """Anything the gateway/session can send as a NUL-framed UTF-8 line."""

    def encode(self) -> str: ...


class XtPacket(BaseModel, ABC):
    """Frozen outbound XT message. Subclasses declare wire parts; encoding is shared."""

    model_config = ConfigDict(frozen=True)

    @abstractmethod
    def parts(self) -> tuple[object, ...]:
        """Ordered XT tokens after the ``%xt%`` prefix (no trailing empty)."""

    def encode(self) -> str:
        return encode_xt_parts(*self.parts())


# --- Single-opcode room / presence replies ---


class JoinRoomPacket(XtPacket):
    """Join-room reply: ``%xt%jr%<internal>%<ext>%<occupants>%``."""

    room_id: int
    ext_id: int
    occupants: str = ""

    def parts(self) -> tuple[object, ...]:
        return ("jr", self.room_id, self.ext_id, self.occupants)


class JoinPlayerPacket(XtPacket):
    """Join-player (igloo) ack: ``%xt%jp%<internal>%<penguin_id>%<ext>%<type>%``."""

    room_id: int
    penguin_id: int
    ext_id: int
    place_type: IglooPlaceType | str = IglooPlaceType.IGLOO

    def parts(self) -> tuple[object, ...]:
        place = (
            self.place_type.value
            if isinstance(self.place_type, IglooPlaceType)
            else self.place_type
        )
        return ("jp", self.room_id, self.penguin_id, self.ext_id, place)


class GetJoinedIglooPacket(XtPacket):
    """Jump-info / joined-igloo payload: ``%xt%gji%<room>%<json>%``."""

    payload: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gji", self.room_id, self.payload)


class ServerJumpPacket(XtPacket):
    """Server-jump confirm reply: ``%xt%sj%<room>%<jumpline>%<confirm_token>%``.

    Distinct from joke broadcast :class:`SendJokePacket` (same bare ``sj`` token,
    different arity / semantics). ``jumpline`` is ``1`` for JumpLine clients.
    """

    jumpline: int = Field(ge=0, le=1)
    confirm_token: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("sj", self.room_id, self.jumpline, self.confirm_token)


class ServerJumpLeavingPacket(XtPacket):
    """Room notify that a penguin is server-jumping: ``%xt%sjf%<room>%<penguin_id>%``."""

    penguin_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("sjf", self.room_id, self.penguin_id)


class AddPlayerPacket(XtPacket):
    """Add-player: ``%xt%ap%<internal>%<player_string>%``."""

    room_id: int
    player_string: str

    def parts(self) -> tuple[object, ...]:
        return ("ap", self.room_id, self.player_string)


class RemovePlayerPacket(XtPacket):
    """Remove-player: ``%xt%rp%<internal>%<penguin_id>%``."""

    room_id: int
    penguin_id: int

    def parts(self) -> tuple[object, ...]:
        return ("rp", self.room_id, self.penguin_id)


class ErrorPacket(XtPacket):
    """Wire error: ``%xt%e%<room>%<code>%``."""

    code: int
    room_id: int = -1

    @field_validator("code", mode="before")
    @classmethod
    def _coerce_wire_error(cls, value: WireError | int) -> int:
        if isinstance(value, WireError):
            return int(value)
        return int(value)

    def parts(self) -> tuple[object, ...]:
        return ("e", self.room_id, self.code)


class HeartbeatPacket(XtPacket):
    """Heartbeat ack: ``%xt%h%<room>%``."""

    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("h", self.room_id)


# --- In-room user broadcasts (single-form outbound opcodes) ---


class SendPositionPacket(XtPacket):
    """Move broadcast: ``%xt%sp%<room>%<penguin_id>%<x>%<y>%``."""

    room_id: int
    penguin_id: int
    x: int
    y: int

    def parts(self) -> tuple[object, ...]:
        return ("sp", self.room_id, self.penguin_id, self.x, self.y)


class SendFramePacket(XtPacket):
    """Frame broadcast: ``%xt%sf%<room>%<penguin_id>%<frame>%``."""

    room_id: int
    penguin_id: int
    frame: int

    def parts(self) -> tuple[object, ...]:
        return ("sf", self.room_id, self.penguin_id, self.frame)


class SendActionPacket(XtPacket):
    """Action broadcast: ``%xt%sa%<room>%<penguin_id>%<action_id>%``."""

    room_id: int
    penguin_id: int
    action_id: int

    def parts(self) -> tuple[object, ...]:
        return ("sa", self.room_id, self.penguin_id, self.action_id)


class SendEmotePacket(XtPacket):
    """Emote broadcast: ``%xt%se%<room>%<penguin_id>%<emote_id>%``."""

    room_id: int
    penguin_id: int
    emote_id: int

    def parts(self) -> tuple[object, ...]:
        return ("se", self.room_id, self.penguin_id, self.emote_id)


class SendSafePacket(XtPacket):
    """Safe-message broadcast: ``%xt%ss%<room>%<penguin_id>%<safe_id>%``."""

    room_id: int
    penguin_id: int
    safe_id: int

    def parts(self) -> tuple[object, ...]:
        return ("ss", self.room_id, self.penguin_id, self.safe_id)


class SendSnowballPacket(XtPacket):
    """Snowball broadcast: ``%xt%sb%<room>%<penguin_id>%<x>%<y>%``."""

    room_id: int
    penguin_id: int
    x: int
    y: int

    def parts(self) -> tuple[object, ...]:
        return ("sb", self.room_id, self.penguin_id, self.x, self.y)


class SendMascotMessagePacket(XtPacket):
    """Mascot scripted-message broadcast: ``%xt%sma%<room>%<penguin_id>%<message_id>%``."""

    room_id: int
    penguin_id: int
    message_id: int

    def parts(self) -> tuple[object, ...]:
        return ("sma", self.room_id, self.penguin_id, self.message_id)


class SendJokePacket(XtPacket):
    """Joke broadcast: ``%xt%sj%<room>%<penguin_id>%<joke_id>%``."""

    room_id: int
    penguin_id: int
    joke_id: int

    def parts(self) -> tuple[object, ...]:
        return ("sj", self.room_id, self.penguin_id, self.joke_id)


class SendStageLinePacket(XtPacket):
    """Stage-line broadcast: ``%xt%sl%<room>%<penguin_id>%<line_id>%``."""

    room_id: int
    penguin_id: int
    line_id: int

    def parts(self) -> tuple[object, ...]:
        return ("sl", self.room_id, self.penguin_id, self.line_id)


class SendTourGuidePacket(XtPacket):
    """Tour-guide broadcast: ``%xt%sg%<room>%<penguin_id>%<message_id>%``."""

    room_id: int
    penguin_id: int
    message_id: int

    def parts(self) -> tuple[object, ...]:
        return ("sg", self.room_id, self.penguin_id, self.message_id)


class FollowPathPacket(XtPacket):
    """Follow-path broadcast: ``%xt%followpath%<room>%<penguin_id>%<path_id>%``."""

    room_id: int
    penguin_id: int
    path_id: int

    def parts(self) -> tuple[object, ...]:
        return ("followpath", self.room_id, self.penguin_id, self.path_id)


class SendMessagePacket(XtPacket):
    """Chat broadcast: ``%xt%sm%<room>%<penguin_id>%<message>%``."""

    room_id: int
    penguin_id: int
    message: str

    def parts(self) -> tuple[object, ...]:
        return ("sm", self.room_id, self.penguin_id, self.message)


class GetCoinsPacket(XtPacket):
    """Coin-balance push: ``%xt%gtc%<room>%<coins>%`` (no raw XT in domain)."""

    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gtc", self.room_id, self.coins)


# --- Waddle / multiplayer (single-form outbound; inbound is ``z#…``) ---


class JoinWaddlePacket(XtPacket):
    """Join-waddle ack: ``%xt%jw%<room>%<waddle_id>%``."""

    room_id: int
    waddle_id: int

    def parts(self) -> tuple[object, ...]:
        return ("jw", self.room_id, self.waddle_id)


class LeaveWaddlePacket(XtPacket):
    """Leave-waddle ack: ``%xt%lw%<room>%<waddle_id>%``."""

    room_id: int
    waddle_id: int

    def parts(self) -> tuple[object, ...]:
        return ("lw", self.room_id, self.waddle_id)


class UpdateWaddlePacket(XtPacket):
    """Seat occupancy update: ``%xt%uw%<room>%<waddle_id>%<seat…>%``."""

    room_id: int
    waddle_id: int
    seats: tuple[str, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("uw", self.room_id, self.waddle_id, *self.seats)


class StartWaddlePacket(XtPacket):
    """Waddle start / arena transfer: ``%xt%sw%<room>%<waddle_id>%[seat_count]%``.

    Timeline Sled primary includes seat capacity after the waddle id; omit
    ``seat_count`` for the thin stub / older two-arg shape.
    """

    room_id: int
    waddle_id: int
    seat_count: int | None = None

    def parts(self) -> tuple[object, ...]:
        if self.seat_count is None:
            return ("sw", self.room_id, self.waddle_id)
        return ("sw", self.room_id, self.waddle_id, self.seat_count)


class GameStatePacket(XtPacket):
    """Get-game-state: ``%xt%gz%<room>%<state…>%``."""

    room_id: int
    state: tuple[object, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("gz", self.room_id, *self.state)


class GameMovePacket(XtPacket):
    """Authoritative move broadcast: ``%xt%zm%<room>%<seat>%<move…>%``.

    ``move`` may be a single token or a tuple of tokens (Find Four ``col,row``;
    Mancala pit + flag; Treasure Hunt ``movie,direction,index``; Card-Jitsu
    ``deal`` + dealt card strings, ``pick`` + instance id, ``power`` /
    ``judge`` follow-ups).
    """

    room_id: int
    seat_index: int
    move: str | int | tuple[object, ...]

    def parts(self) -> tuple[object, ...]:
        if isinstance(self.move, tuple):
            return ("zm", self.room_id, self.seat_index, *self.move)
        return ("zm", self.room_id, self.seat_index, self.move)


class CardJitsuWaterGameMovePacket(XtPacket):
    """Water board ``zm`` body: ``%xt%zm%<cmd>&<arg>&…%`` (no room prefix).

    Timeline / Houdini Water joins command tokens with ``&`` into one XT field
    (``bi``, ``pt``, ``pm``, ``gw``, …). Mirrors Fire's room-less fan-out shape
    while keeping the Water ``&`` contract. AS2 and AS3 share this layout.
    """

    tokens: tuple[object, ...]

    def parts(self) -> tuple[object, ...]:
        body = "&".join(str(token) for token in self.tokens)
        return ("zm", body)


class GameOverPacket(XtPacket):
    """Game-over settle: ``%xt%zo%<room>%<coins>%`` (+ optional stamp end-screen).

    Houdini solo ``zo`` appends stamp fields when present:
    ``%<recent_ids>%<owned_in_group>%<group_total>%<owned_all>%``.
    Stub titles omit them (short form); Bean Counters, Puffle Round-Up,
    Hydro-Hopper, Ice Fishing, and Cart Surfer always emit the long form.
    """

    room_id: int
    coins: int
    recent_stamp_ids: str | None = None
    stamps_collected: int | None = None
    stamps_total: int | None = None
    total_stamps: int | None = None

    def parts(self) -> tuple[object, ...]:
        if (
            self.recent_stamp_ids is None
            or self.stamps_collected is None
            or self.stamps_total is None
            or self.total_stamps is None
        ):
            return ("zo", self.room_id, self.coins)
        return (
            "zo",
            self.room_id,
            self.coins,
            self.recent_stamp_ids,
            self.stamps_collected,
            self.stamps_total,
            self.total_stamps,
        )


class JoinGamePacket(XtPacket):
    """Match-entry ack (`w#jx`): ``%xt%jx%<room>%<ext_id>%``."""

    room_id: int
    ext_id: int

    def parts(self) -> tuple[object, ...]:
        return ("jx", self.room_id, self.ext_id)


# --- Table seats (single-form outbound; inbound is ``a#…``) ---


class JoinTablePacket(XtPacket):
    """Join-table ack: ``%xt%jt%<room>%<table_id>%<seat>%`` (1-based seat)."""

    room_id: int
    table_id: int
    seat: int

    def parts(self) -> tuple[object, ...]:
        return ("jt", self.room_id, self.table_id, self.seat)


class LeaveTablePacket(XtPacket):
    """Leave-table ack: ``%xt%lt%<room>%``."""

    room_id: int

    def parts(self) -> tuple[object, ...]:
        return ("lt", self.room_id)


class UpdateTablePacket(XtPacket):
    """Table population update: ``%xt%ut%<room>%<table_id>%<player_count>%``."""

    room_id: int
    table_id: int
    player_count: int

    def parts(self) -> tuple[object, ...]:
        return ("ut", self.room_id, self.table_id, self.player_count)


class GetTablesPacket(XtPacket):
    """Room table population: ``%xt%gt%<room>%<id|names…>%``."""

    room_id: int
    entries: tuple[str, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("gt", self.room_id, *self.entries)


class JoinTableGamePacket(XtPacket):
    """Table active-game join ack: ``%xt%jz%<seat>%`` (0-based seat).

    Clean-room: Timeline table ``jz`` seat index + MIT Houdini Connect Four
    ``jz`` seat_id (not Card-Jitsu's nick/color/belt form).
    """

    seat_index: int

    def parts(self) -> tuple[object, ...]:
        return ("jz", self.seat_index)


class UpdateTableGamePacket(XtPacket):
    """Table active-game seat announce: ``%xt%uz%<seat>%<nickname>%``."""

    seat_index: int
    nickname: str

    def parts(self) -> tuple[object, ...]:
        return ("uz", self.seat_index, self.nickname)


class StartTableGamePacket(XtPacket):
    """Table game start: ``%xt%sz%<name>%`` (Timeline name token).

    Houdini emits a bare ``sz``; Timeline primary uses the game name
    (``FindFour``, ``Mancala``, ``CardJitsu``, …). Empty ``game_name``
    yields bare ``sz``.
    """

    game_name: str = "FindFour"

    def parts(self) -> tuple[object, ...]:
        if self.game_name:
            return ("sz", self.game_name)
        return ("sz",)


class CloseTableGamePacket(XtPacket):
    """Table opponent-left / forfeit close: ``%xt%cz%<nickname>%``."""

    nickname: str

    def parts(self) -> tuple[object, ...]:
        return ("cz", self.nickname)


class JoinSledGamePacket(XtPacket):
    """Sled arena join ack: ``%xt%jz%<seat>%<nick>%<color>%<tube>%``.

    Clean-room: Timeline SledRacing ``joinGame`` form (seat / nick / color /
    tube) as primary; tube is the hand/sled item id (0 = default inner tube).
    """

    seat_index: int
    nickname: str
    color: int
    tube: int = 0

    def parts(self) -> tuple[object, ...]:
        return ("jz", self.seat_index, self.nickname, self.color, self.tube)


class UpdateSledGamePacket(XtPacket):
    """Sled arena roster: ``%xt%uz%<joined>%<nick|color|tube|nick…>%``.

    Timeline primary sends joined count then one roster string per ready seat
    (``nick|color|tube|nick``). MIT Houdini secondary uses total seats + the
    same roster tokens as separate XT args.
    """

    players: tuple[str, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("uz", len(self.players), *self.players)


# --- Puffle (single-form outbound; inbound is ``p#…``) ---


class GetPlayerPufflesPacket(XtPacket):
    """Player puffles list: ``%xt%pg%<room>%<puffles>%``."""

    puffles: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pg", self.room_id, self.puffles)


class GetMyPufflesPacket(XtPacket):
    """Own puffles list: ``%xt%pgu%<room>%<puffles>%``."""

    puffles: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pgu", self.room_id, self.puffles)


class AdoptPufflePacket(XtPacket):
    """Adopt ack: ``%xt%pn%<room>%<coins>%<puffle>%``."""

    coins: int
    puffle: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pn", self.room_id, self.coins, self.puffle)


class MovePufflePacket(XtPacket):
    """Puffle move broadcast: ``%xt%pm%<room>%<puffle_id>%<x>%<y>%``."""

    room_id: int
    puffle_id: int
    x: int
    y: int

    def parts(self) -> tuple[object, ...]:
        return ("pm", self.room_id, self.puffle_id, self.x, self.y)


class WalkPufflePacket(XtPacket):
    """Walk toggle broadcast: ``%xt%pw%<room>%<penguin_id>%<puffle>%``."""

    room_id: int
    penguin_id: int
    puffle: str

    def parts(self) -> tuple[object, ...]:
        return ("pw", self.room_id, self.penguin_id, self.puffle)


class PlayPufflePacket(XtPacket):
    """Play ack: ``%xt%pp%<room>%<puffle>%<play_type>%``."""

    puffle: str
    play_type: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pp", self.room_id, self.puffle, self.play_type)


class PuffleFramePacket(XtPacket):
    """Puffle frame broadcast: ``%xt%ps%<room>%<puffle_id>%<frame>%``."""

    room_id: int
    puffle_id: int
    frame: int

    def parts(self) -> tuple[object, ...]:
        return ("ps", self.room_id, self.puffle_id, self.frame)


class RestPufflePacket(XtPacket):
    """Rest ack: ``%xt%pr%<room>%<puffle>%``."""

    puffle: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pr", self.room_id, self.puffle)


class TreatPufflePacket(XtPacket):
    """Treat ack: ``%xt%pt%<room>%<coins>%<puffle>%<treat_id>%``."""

    coins: int
    puffle: str
    treat_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pt", self.room_id, self.coins, self.puffle, self.treat_id)


class FeedPufflePacket(XtPacket):
    """Feed ack: ``%xt%pf%<room>%<coins>%<puffle>%``."""

    coins: int
    puffle: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pf", self.room_id, self.coins, self.puffle)


class BathPufflePacket(XtPacket):
    """Bath ack: ``%xt%pb%<room>%<coins>%<puffle>%``."""

    coins: int
    puffle: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pb", self.room_id, self.coins, self.puffle)


class InitInteractionPlayPacket(XtPacket):
    """Interaction play init: ``%xt%pip%<room>%<puffle_id>%<x>%<y>%``."""

    room_id: int
    puffle_id: int
    x: int
    y: int

    def parts(self) -> tuple[object, ...]:
        return ("pip", self.room_id, self.puffle_id, self.x, self.y)


class InitInteractionRestPacket(XtPacket):
    """Interaction rest init: ``%xt%pir%<room>%<puffle_id>%<x>%<y>%``."""

    room_id: int
    puffle_id: int
    x: int
    y: int

    def parts(self) -> tuple[object, ...]:
        return ("pir", self.room_id, self.puffle_id, self.x, self.y)


class InteractionPlayPacket(XtPacket):
    """Interaction play: ``%xt%ip%<room>%<puffle>%<x>%<y>%``."""

    puffle: str
    x: int
    y: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("ip", self.room_id, self.puffle, self.x, self.y)


class InteractionRestPacket(XtPacket):
    """Interaction rest: ``%xt%ir%<room>%<puffle>%<x>%<y>%``."""

    puffle: str
    x: int
    y: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("ir", self.room_id, self.puffle, self.x, self.y)


class InteractionFeedPacket(XtPacket):
    """Interaction feed: ``%xt%if%<room>%<coins>%<puffle>%<x>%<y>%``."""

    coins: int
    puffle: str
    x: int
    y: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("if", self.room_id, self.coins, self.puffle, self.x, self.y)


class GetMyPuffleStatsPacket(XtPacket):
    """Own puffle stats: ``%xt%pgmps%<room>%<stats>%``."""

    stats: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pgmps", self.room_id, self.stats)


class GetPuffleCareItemsPacket(XtPacket):
    """Care-item inventory: ``%xt%pgpi%<room>%<*item|qty>%``."""

    items: tuple[str, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pgpi", self.room_id, *self.items)


class AddPuffleCareItemPacket(XtPacket):
    """Buy care-item ack: ``%xt%papi%<room>%<item_id>%<quantity>%<coins>%``."""

    item_id: int
    quantity: int
    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("papi", self.room_id, self.item_id, self.quantity, self.coins)


class CareItemDeliveredPacket(XtPacket):
    """Care-item delivery broadcast: ``%xt%pcid%<room>%<penguin_id>%<delivery>%``."""

    penguin_id: int
    delivery: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pcid", self.room_id, self.penguin_id, self.delivery)


class CheckPuffleNamePacket(XtPacket):
    """Name-check ack: ``%xt%checkpufflename%<room>%<name>%<ok>%``."""

    name: str
    ok: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("checkpufflename", self.room_id, self.name, self.ok)


class CheckPuffleNameShortPacket(XtPacket):
    """Short name-check ack: ``%xt%pcn%<room>%<name>%<ok>%``."""

    name: str
    ok: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("pcn", self.room_id, self.name, self.ok)


class GetPuffleHandlerPacket(XtPacket):
    """Puffle-handler flag: ``%xt%phg%<room>%<enabled>%``."""

    enabled: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("phg", self.room_id, self.enabled)


class PuffleTrickPacket(XtPacket):
    """Walking-puffle trick broadcast: ``%xt%puffletrick%<room>%<penguin_id>%<trick_id>%``."""

    penguin_id: int
    trick_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("puffletrick", self.room_id, self.penguin_id, self.trick_id)


class GetDigCooldownPacket(XtPacket):
    """Dig cooldown remaining: ``%xt%getdigcooldown%<room>%<seconds>%``."""

    seconds: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("getdigcooldown", self.room_id, self.seconds)


class PuffleDigPacket(XtPacket):
    """Dig treasure broadcast: ``%xt%puffledig%<room>%…``."""

    penguin_id: int
    puffle_id: int
    treasure_type: int
    item_id: int
    quantity: int
    first_dig: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "puffledig",
            self.room_id,
            self.penguin_id,
            self.puffle_id,
            self.treasure_type,
            self.item_id,
            self.quantity,
            self.first_dig,
        )


class NoDigPacket(XtPacket):
    """Empty dig result: ``%xt%nodig%<room>%<penguin_id>%<flag>%``."""

    penguin_id: int
    flag: int = 1
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("nodig", self.room_id, self.penguin_id, self.flag)


class RevealGoldPufflePacket(XtPacket):
    """Gold puffle reveal broadcast: ``%xt%revealgoldpuffle%<room>%<penguin_id>%``."""

    penguin_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("revealgoldpuffle", self.room_id, self.penguin_id)


class GoldNuggetCurrenciesPacket(XtPacket):
    """Nugget currency push: ``%xt%currencies%<room>%1|<nuggets>%``."""

    nuggets: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("currencies", self.room_id, f"1|{self.nuggets}")


class GoldOberryPacket(XtPacket):
    """Gold O'Berry effect broadcast: ``%xt%oberry%<room>%<penguin_id>%<puffle_id>%``."""

    penguin_id: int
    puffle_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("oberry", self.room_id, self.penguin_id, self.puffle_id)


class PuffleSwapPacket(XtPacket):
    """Igloo/backyard swap broadcast: ``%xt%puffleswap%<room>%<puffle_id>%<place>%``."""

    puffle_id: int
    place: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("puffleswap", self.room_id, self.puffle_id, self.place)


class PuffleWalkSwapPacket(XtPacket):
    """Walking-puffle swap broadcast: ``%xt%pufflewalkswap%<room>%…``."""

    penguin_id: int
    puffle_id: int
    puffle_type_id: int
    walked: int = 1
    hat: int = 0
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        # Client contract: type id, empty creature slot, walked flag, hat.
        return (
            "pufflewalkswap",
            self.room_id,
            self.penguin_id,
            self.puffle_id,
            self.puffle_type_id,
            "",
            self.walked,
            self.hat,
        )


class ReturnPufflePacket(XtPacket):
    """Return/release puffle broadcast: ``%xt%prp%<room>%<puffle_id>%``."""

    puffle_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("prp", self.room_id, self.puffle_id)


class UpdatePuffleHatPacket(XtPacket):
    """Puffle hat update broadcast: ``%xt%puphi%<room>%<puffle_id>%<hat_id>%``."""

    puffle_id: int
    hat_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("puphi", self.room_id, self.puffle_id, self.hat_id)


class CareStationMenuPacket(XtPacket):
    """Care-station option list: ``%xt%carestationmenu%<room>%<*options>%``."""

    options: tuple[str, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("carestationmenu", self.room_id, *self.options)


class CareStationMenuChoicePacket(XtPacket):
    """Care-station choice broadcast: ``%xt%carestationmenuchoice%<room>%…``."""

    penguin_id: int
    item_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("carestationmenuchoice", self.room_id, self.penguin_id, self.item_id)


# --- Igloo furniture / decoration (single-form outbound; inbound is ``g#…``) ---


class GetFurniturePacket(XtPacket):
    """Owned furniture list: ``%xt%gf%<room>%<furniture>%``."""

    furniture: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gf", self.room_id, self.furniture)


class GetIglooInventoryPacket(XtPacket):
    """AS3 igloo inventory: ``%xt%gii%<room>%<furniture>%<floors>%<igloos>%<locations>%``."""

    furniture: str
    floors: str = ""
    igloos: str = ""
    locations: str = ""
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "gii",
            self.room_id,
            self.furniture,
            self.floors,
            self.igloos,
            self.locations,
        )


class AddFurniturePacket(XtPacket):
    """Buy furniture ack: ``%xt%af%<room>%<furniture_id>%<coins>%``."""

    furniture_type_id: int
    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("af", self.room_id, self.furniture_type_id, self.coins)


class AddFloorPacket(XtPacket):
    """Buy floor ack: ``%xt%ag%<room>%<floor_id>%<coins>%``."""

    floor_id: int
    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("ag", self.room_id, self.floor_id, self.coins)


class AddIglooTypePacket(XtPacket):
    """Buy igloo type ack: ``%xt%au%<room>%<igloo_type_id>%<coins>%``."""

    igloo_type_id: int
    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("au", self.room_id, self.igloo_type_id, self.coins)


class AddLocationPacket(XtPacket):
    """Buy location ack: ``%xt%aloc%<room>%<location_id>%<coins>%``."""

    location_id: int
    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("aloc", self.room_id, self.location_id, self.coins)


class GetIglooDetailsPacket(XtPacket):
    """Igloo details: ``%xt%gm%<room>%<owner_id>%<details>%``."""

    owner_id: int
    details: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gm", self.room_id, self.owner_id, self.details)


# --- Clothing inventory / outfit (single-form outbound; inbound is ``i#`` / ``s#``) ---


class GetInventoryPacket(XtPacket):
    """Owned clothing list: ``%xt%gi%<room>%<id>%<id>…%``."""

    item_ids: tuple[int, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gi", self.room_id, *self.item_ids)


class AddItemPacket(XtPacket):
    """Buy clothing ack: ``%xt%ai%<room>%<item_id>%<coins>%``."""

    item_id: int
    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("ai", self.room_id, self.item_id, self.coins)


class UpdatePlayerClothingPacket(XtPacket):
    """Outfit equip/remove broadcast: ``%xt%<upc|uph|…>%<room>%<penguin_id>%<item_id>%``.

    ``item_id=0`` unequips (color cannot unequip on the wire).
    """

    action: SettingAction
    penguin_id: int
    item_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (self.action.value, self.room_id, self.penguin_id, self.item_id)


# --- Mail / postcards (single-form outbound; inbound is ``l#``) ---


class StartMailPacket(XtPacket):
    """Mail engine start: ``%xt%mst%<room>%<unread>%<total>%``."""

    unread: int
    total: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("mst", self.room_id, self.unread, self.total)


class GetMailPacket(XtPacket):
    """Mailbox list: ``%xt%mg%<room>%<row>%…%`` (row = pipe fields)."""

    rows: tuple[str, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("mg", self.room_id, *self.rows)


class SendMailPacket(XtPacket):
    """Send postcard ack: ``%xt%ms%<room>%<coins>%<status>%``."""

    coins: int
    status: MailSendStatus
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("ms", self.room_id, self.coins, int(self.status))


class MailReceivedPacket(XtPacket):
    """Live postcard push: ``%xt%mr%<room>%<nick>%<sender>%<type>%<details>%<ts>%<id>%``."""

    sender_nickname: str
    sender_id: int
    postcard_type_id: int
    details: str
    sent_at: int
    mail_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "mr",
            self.room_id,
            self.sender_nickname,
            self.sender_id,
            self.postcard_type_id,
            self.details,
            self.sent_at,
            self.mail_id,
        )


class DeleteMailFromPlayerPacket(XtPacket):
    """Delete-by-sender ack: ``%xt%mdp%<room>%<remaining>%``."""

    remaining: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("mdp", self.room_id, self.remaining)


# --- Buddy / friends list (single-form outbound; inbound is ``b#``) ---


class GetBuddiesPacket(XtPacket):
    """Buddy list: ``%xt%gb%<room>%<id|nick|online>%…%``."""

    rows: tuple[str, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gb", self.room_id, *self.rows)


class BuddyFindPacket(XtPacket):
    """Buddy find: ``%xt%bf%<room>%<place_ext_id>%``."""

    place_ext_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("bf", self.room_id, self.place_ext_id)


class BuddyRequestPacket(XtPacket):
    """Inbound buddy request notify: ``%xt%br%<room>%<penguin_id>%<nickname>%``."""

    penguin_id: int
    nickname: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("br", self.room_id, self.penguin_id, self.nickname)


class BuddyAcceptPacket(XtPacket):
    """Buddy accept ack / notify: ``%xt%ba%<room>%<buddy_id>%<nickname>%<online>%``."""

    buddy_id: int
    nickname: str
    online: int = 0
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("ba", self.room_id, self.buddy_id, self.nickname, int(self.online))


class RemoveBuddyPacket(XtPacket):
    """Remove-buddy ack / notify: ``%xt%rb%<room>%<buddy_id>%``."""

    buddy_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("rb", self.room_id, self.buddy_id)


# --- Ignore / block list (single-form outbound; inbound is ``n#``) ---


class GetIgnoreListPacket(XtPacket):
    """Ignore list: ``%xt%gn%<room>%<id|nick>%…%``."""

    rows: tuple[str, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gn", self.room_id, *self.rows)


class AddIgnorePacket(XtPacket):
    """Add-ignore ack: ``%xt%an%<room>%<ignored_id>%<nickname>%``."""

    ignored_id: int
    nickname: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("an", self.room_id, self.ignored_id, self.nickname)


class RemoveIgnorePacket(XtPacket):
    """Remove-ignore ack: ``%xt%rn%<room>%<ignored_id>%``."""

    ignored_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("rn", self.room_id, self.ignored_id)


# --- Login success ---


class LoginSuccessPacket(XtPacket):
    """Login ``l`` reply after Argon2id verify + confirm mint.

    AS2: ``%xt%l%-1%<id>%<confirm>%<friends>%<world_bars>%``
    AS3: ``%xt%l%-1%<id>|<swid>%<confirm>%<login_key>%<world_bars>%<email>%``
    """

    penguin_id: int
    confirm_token: str
    world_bars: str
    capability: Capability = Capability.AS3
    swid: str = ""
    login_key: str = ""
    email_masked: str = ""
    friends_worlds: str = ""
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        if self.capability is Capability.AS2:
            return (
                "l",
                self.room_id,
                self.penguin_id,
                self.confirm_token,
                self.friends_worlds,
                self.world_bars,
            )
        player_data = f"{self.penguin_id}|{self.swid}"
        login_key = self.login_key or self.confirm_token
        return (
            "l",
            self.room_id,
            player_data,
            self.confirm_token,
            login_key,
            self.world_bars,
            self.email_masked,
        )


# --- Join-server spine stubs ---


class JoinServerPacket(XtPacket):
    """Join-server ack stub: ``%xt%js%-1%<penguin_id>%<agent>%<moderator>%``."""

    penguin_id: int
    room_id: int = -1
    agent: int = 0
    moderator: ModeratorLevel = ModeratorLevel.NONE

    def parts(self) -> tuple[object, ...]:
        return (
            "js",
            self.room_id,
            self.penguin_id,
            self.agent,
            int(self.moderator),
        )


class GetPlayerStampsPacket(XtPacket):
    """Player stamp book: ``%xt%gps%<room>%<penguin_id>%<id|id|…>%``."""

    penguin_id: int
    stamp_ids: tuple[int, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        stamps = "|".join(str(stamp_id) for stamp_id in self.stamp_ids)
        return ("gps", self.room_id, self.penguin_id, stamps)


class StampEarnedPacket(XtPacket):
    """Stamp-earned notify: ``%xt%aabs%<room>%<stamp_id>%``."""

    stamp_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("aabs", self.room_id, self.stamp_id)


class GetRecentlyEarnedStampsPacket(XtPacket):
    """Recently earned stamps: ``%xt%gmres%<room>%<id|id|…>%``."""

    stamp_ids: tuple[int, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        stamps = "|".join(str(stamp_id) for stamp_id in self.stamp_ids)
        return ("gmres", self.room_id, stamps)


class GetStampBookCoverPacket(XtPacket):
    """Stamp-book cover: ``%xt%gsbcd%<room>%<color>%<hl>%<pattern>%<icon>%…%``.

    Each optional placement arg is ``type|id|x|y|rotation|depth``.
    """

    color: int | str = 1
    highlight: int | str = 1
    pattern: int | str = 0
    icon: int | str = 1
    placements: tuple[str, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "gsbcd",
            self.room_id,
            self.color,
            self.highlight,
            self.pattern,
            self.icon,
            *self.placements,
        )


class SetStampBookCoverPacket(XtPacket):
    """Stamp-book cover save ack: ``%xt%ssbcd%<room>%success%``."""

    status: str = "success"
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("ssbcd", self.room_id, self.status)


class GetAgentStatusPacket(XtPacket):
    """EPF agent status: ``%xt%epfga%<room>%<0|1>%``."""

    is_agent: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("epfga", self.room_id, self.is_agent)


class SetAgentStatusPacket(XtPacket):
    """EPF agent activate ack: ``%xt%epfsa%<room>%<1>%``."""

    is_agent: int = 1
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("epfsa", self.room_id, self.is_agent)


class GetAgentPointsPacket(XtPacket):
    """EPF medals: ``%xt%epfgr%<room>%<career>%<agent>%``."""

    career_medals: int
    agent_medals: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("epfgr", self.room_id, self.career_medals, self.agent_medals)


class GetFieldOpStatusPacket(XtPacket):
    """Field-op status: ``%xt%epfgf%<room>%<status>%``."""

    status: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("epfgf", self.room_id, self.status)


class SetFieldOpStatusPacket(XtPacket):
    """Field-op advance ack: ``%xt%epfsf%<room>%<status>%``."""

    status: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("epfsf", self.room_id, self.status)


class AddEpfItemPacket(XtPacket):
    """EPF medal shop purchase: ``%xt%epfai%<room>%<agent_medals>%``."""

    agent_medals: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("epfai", self.room_id, self.agent_medals)


class GetEpfMessagesPacket(XtPacket):
    """EPF COM messages: ``%xt%epfgm%<room>%<unread>%<msg|…>%…%``."""

    has_unread: int
    messages: tuple[str, ...] = ()
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("epfgm", self.room_id, self.has_unread, *self.messages)


class SpyPhonePacket(XtPacket):
    """Spy-phone open ack: ``%xt%spy%<room>%<ready>%``."""

    ready: int = 1
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("spy", self.room_id, self.ready)


class GetSpyDrillsPacket(XtPacket):
    """Spy Drills offer: ``%xt%zr%<room>%<id,id,id>%<difficulty>%``."""

    drills_token: str
    difficulty: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("zr", self.room_id, self.drills_token, self.difficulty)


class CheckEpfMedalPacket(XtPacket):
    """EPF medal-stamp check: ``%xt%epfsf%<room>%<code>%[stamp_id]%``."""

    code: str
    stamp_id: int | None = None
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        if self.stamp_id is None:
            return ("epfsf", self.room_id, self.code)
        return ("epfsf", self.room_id, self.code, self.stamp_id)


# --- Toy bag / open book (single-form outbound; inbound is ``t#``) ---


class AddToyPacket(XtPacket):
    """Open toy / book broadcast: ``%xt%at%<room>%<penguin_id>%<toy_id>%``."""

    penguin_id: int
    toy_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("at", self.room_id, self.penguin_id, self.toy_id)


class RemoveToyPacket(XtPacket):
    """Close toy / book broadcast: ``%xt%rt%<room>%<penguin_id>%``."""

    penguin_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("rt", self.room_id, self.penguin_id)


# --- Ninja / Sensei entry (single-form outbound; inbound is ``ni#``) ---


class GetNinjaRanksPacket(XtPacket):
    """Ninja ranks reply: ``%xt%gnr%<room>%<id>%<belt>%<fire>%<water>%<snow>%``."""

    penguin_id: int
    belt_rank: int = 0
    fire_rank: int = 0
    water_rank: int = 0
    snow_rank: int = 0
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "gnr",
            self.room_id,
            self.penguin_id,
            self.belt_rank,
            self.fire_rank,
            self.water_rank,
            self.snow_rank,
        )


class GetNinjaLevelPacket(XtPacket):
    """Ninja belt level: ``%xt%gnl%<room>%<rank>%<percent>%<max>%``."""

    belt_rank: int
    progress_percent: int
    max_levels: int = 10
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "gnl",
            self.room_id,
            self.belt_rank,
            self.progress_percent,
            self.max_levels,
        )


class GetNinjaCardsPacket(XtPacket):
    """Card-Jitsu cards: ``%xt%gcd%<room>%<id,qty|…>%``."""

    cards: str = ""
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gcd", self.room_id, self.cards)


class GetFireLevelPacket(XtPacket):
    """Fire level: ``%xt%gfl%<room>%<rank>%<percent>%<max>%``."""

    fire_rank: int
    progress_percent: int
    max_levels: int = 5
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "gfl",
            self.room_id,
            self.fire_rank,
            self.progress_percent,
            self.max_levels,
        )


class GetWaterLevelPacket(XtPacket):
    """Water level: ``%xt%gwl%<room>%<rank>%<percent>%<max>%``."""

    water_rank: int
    progress_percent: int
    max_levels: int = 5
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "gwl",
            self.room_id,
            self.water_rank,
            self.progress_percent,
            self.max_levels,
        )


class GetSnowLevelPacket(XtPacket):
    """Snow level: ``%xt%gsl%<room>%<rank>%<progress>%<max>%``."""

    snow_rank: int
    snow_progress: int
    max_levels: int = 24
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "gsl",
            self.room_id,
            self.snow_rank,
            self.snow_progress,
            self.max_levels,
        )


# --- Card-Jitsu mat / matchmaking (single-form outbound; inbound is ``z#``) ---


class JoinCardMatchmakingPacket(XtPacket):
    """Join Card-Jitsu matchmaking ack: ``%xt%jmm%<nickname>%``."""

    nickname: str

    def parts(self) -> tuple[object, ...]:
        return ("jmm", self.nickname)


class TickCardMatchmakingPacket(XtPacket):
    """Matchmaking tick: ``%xt%tmm%<tick>%<nickname…>%``."""

    tick: int
    nicknames: tuple[str, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("tmm", self.tick, *self.nicknames)


class StartCardMatchPacket(XtPacket):
    """Matched Card-Jitsu start: ``%xt%scard%<room>%<waddle>%<seats>%<tick>%<roster…>%``."""

    room_ext_id: int
    waddle_id: int
    seat_count: int
    tick: int = 0
    roster: tuple[str, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return (
            "scard",
            self.room_ext_id,
            self.waddle_id,
            self.seat_count,
            self.tick,
            *self.roster,
        )


class StartCardJitsuFireMatchPacket(XtPacket):
    """Fire mat start: ``%xt%cjms%<waddle>%<arena>%<stamp>%<mode>%<roster…>%``.

    Roster is Timeline-shaped: all colors, then belts, then penguin ids
    (length ``seat_count`` each).
    """

    waddle_id: int
    arena_ext_id: int
    stamp_room_ext_id: int = -997
    mode: int = 2
    colors: tuple[int, ...] = ()
    belts: tuple[int, ...] = ()
    penguin_ids: tuple[int, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return (
            "cjms",
            self.waddle_id,
            self.arena_ext_id,
            self.stamp_room_ext_id,
            self.mode,
            *self.colors,
            *self.belts,
            *self.penguin_ids,
        )


class CardJitsuFireGameMovePacket(XtPacket):
    """Fire board ``zm`` fan-out: ``%xt%zm%<subtoken>%<args…>%`` (no room prefix).

    Timeline / Houdini Fire clients expect subtoken-first payloads (``is``, ``ub``,
    ``sb``, ``rb``, ``nt``, …). Shared seat-prefixed :class:`GameMovePacket` stays
    for classic mats / tables.
    """

    subtoken: str
    args: tuple[object, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("zm", self.subtoken, *self.args)


class StartCardJitsuWaterMatchPacket(XtPacket):
    """Water mat start: ``%xt%cjms%<waddle>%<arena>%<stamp>%<mode>%<roster…>%``.

    Same Timeline ``cjms`` shape as Fire; default stamp room ``-995``.
    """

    waddle_id: int
    arena_ext_id: int
    stamp_room_ext_id: int = -995
    mode: int = 2
    colors: tuple[int, ...] = ()
    belts: tuple[int, ...] = ()
    penguin_ids: tuple[int, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return (
            "cjms",
            self.waddle_id,
            self.arena_ext_id,
            self.stamp_room_ext_id,
            self.mode,
            *self.colors,
            *self.belts,
            *self.penguin_ids,
        )


class MultiplayerSessionKeyPacket(XtPacket):
    """Card-Jitsu Snow handoff: ``%xt%mpsk%<room>%<session_key>%<mode>%``.

    Timeline wires this when a client enters Snow game room ``996`` (external
    CJS / Snowflake client). Mode is typically ``smart``.
    """

    room_id: int
    session_key: str
    mode: str = "smart"

    def parts(self) -> tuple[object, ...]:
        return ("mpsk", self.room_id, self.session_key, self.mode)


class UpdateCardGamePacket(XtPacket):
    """Card-Jitsu roster update: ``%xt%uz%<seat|nick|color|belt…>%``."""

    players: tuple[str, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("uz", *self.players)


class StartCardGamePacket(XtPacket):
    """Card-Jitsu game start: ``%xt%sz%``."""

    def parts(self) -> tuple[object, ...]:
        return ("sz",)


class JoinCardGameSeatPacket(XtPacket):
    """Join Card-Jitsu seat: ``%xt%jz%<seat>%<nick>%<color>%<belt>%``."""

    seat_index: int
    nickname: str
    color: int
    belt_rank: int = 0

    def parts(self) -> tuple[object, ...]:
        return ("jz", self.seat_index, self.nickname, self.color, self.belt_rank)


class CloseCardGamePacket(XtPacket):
    """Opponent left Card-Jitsu: ``%xt%cz%<nickname>%``."""

    nickname: str

    def parts(self) -> tuple[object, ...]:
        return ("cz", self.nickname)


class CardMatchOverPacket(XtPacket):
    """Card-Jitsu match over: ``%xt%czo%<unused>%<winner_seat>%[card_ids…]%``."""

    unused: int = 0
    winner_seat: int
    winning_card_ids: tuple[int, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return ("czo", self.unused, self.winner_seat, *self.winning_card_ids)


class AwardNinjaBeltPacket(XtPacket):
    """Belt award: ``%xt%cza%<belt_rank>%``."""

    belt_rank: int

    def parts(self) -> tuple[object, ...]:
        return ("cza", self.belt_rank)


class LoadPlayerPacket(XtPacket):
    """Load-player stub: ``%xt%lp%-1%<player>%<id>%0%0%0%0%0%0%``."""

    player_string: str
    penguin_id: int
    room_id: int = -1
    zeros: tuple[int, ...] = Field(default=(0, 0, 0, 0, 0, 0))

    def parts(self) -> tuple[object, ...]:
        return ("lp", self.room_id, self.player_string, self.penguin_id, *self.zeros)


# --- Redemption codes (single-form outbound; inbound is ``red#``) ---


class JoinRedeemPacket(XtPacket):
    """Join-redeem ack: ``%xt%rjs%<room>%<books>%<server>%<member>%``."""

    redeemed_books: str = ""
    server_name: str = "timesio"
    is_member: int = 0
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "rjs",
            self.room_id,
            self.redeemed_books,
            self.server_name,
            self.is_member,
        )


class RedeemCodePacket(XtPacket):
    """Standard redeem reply: ``%xt%rsc%<room>%<type>%<awards>%<coins>%``."""

    code_type: str
    awards: str = ""
    coins: int | str = 0
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("rsc", self.room_id, self.code_type, self.awards, self.coins)


class RedeemCatalogPreviewPacket(XtPacket):
    """Catalog / treasure-book preview: ``%xt%rsc%<room>%treasurebook%…%``."""

    unlock_count: int
    owned_ids: str = ""
    catalog_redeem_count: int = 0
    reserved: int = 0
    has_awards: int = 0
    awards: str = ""
    room_id: int = -1
    wire_type: str = "treasurebook"

    def parts(self) -> tuple[object, ...]:
        return (
            "rsc",
            self.room_id,
            self.wire_type,
            self.unlock_count,
            self.owned_ids,
            self.catalog_redeem_count,
            self.reserved,
            self.has_awards,
            self.awards,
        )


class RedeemCatalogCartPacket(XtPacket):
    """Treasure-book cart result: ``%xt%rscrt%<room>%<awards>%<coins>%``."""

    awards: str = ""
    coins: int | str = ""
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("rscrt", self.room_id, self.awards, self.coins)


# --- Party event cookie / quest (single-form outbound; inbound is ``party#…``) ---


class PartyCookiePacket(XtPacket):
    """Party cookie dump: ``%xt%partycookie%<room>%<json>%``."""

    cookie_json: str
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("partycookie", self.room_id, self.cookie_json)


class PartyQuestUpdatePacket(XtPacket):
    """Quest coin grant ack: ``%xt%qtupdate%<room>%<coins>%``."""

    coins: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("qtupdate", self.room_id, self.coins)


# --- Player avatar transform (single-form outbound; inbound is ``pt#spts``) ---


class SetPlayerTransformationPacket(XtPacket):
    """Avatar transform broadcast: ``%xt%spts%<room>%<penguin_id>%<avatar_id>%``."""

    penguin_id: int
    avatar_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("spts", self.room_id, self.penguin_id, self.avatar_id)


# --- Sound Studio music tracks (single-form outbound; inbound is ``musictrack#``) ---


class BroadcastingMusicTracksPacket(XtPacket):
    """Studio playlist: ``%xt%broadcastingmusictracks%<room>%<count>%<pos>%<rows>%``."""

    track_count: int = 0
    playlist_position: int = -1
    tracks: str = ""
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "broadcastingmusictracks",
            self.room_id,
            self.track_count,
            self.playlist_position,
            self.tracks,
        )


class GetMyMusicTracksPacket(XtPacket):
    """Own tracks: ``%xt%getmymusictracks%<room>%<count>%<rows>%``."""

    track_count: int = 0
    tracks: str = ""
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("getmymusictracks", self.room_id, self.track_count, self.tracks)


class GetSharedMusicTracksPacket(XtPacket):
    """Shared tracks: ``%xt%getsharedmusictracks%<room>%<count>%<rows>%``."""

    track_count: int = 0
    tracks: str = ""
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("getsharedmusictracks", self.room_id, self.track_count, self.tracks)


class LoadMusicTrackPacket(XtPacket):
    """Load score: ``%xt%loadmusictrack%<room>%<id>%<name>%<share>%<pat>%<hash>%<likes>%``."""

    track_id: int
    name: str
    sharing: int
    pattern: str
    pattern_hash: str
    likes: int = 0
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "loadmusictrack",
            self.room_id,
            self.track_id,
            self.name,
            self.sharing,
            self.pattern,
            self.pattern_hash,
            self.likes,
        )


class SaveMyMusicTrackPacket(XtPacket):
    """Save ack: ``%xt%savemymusictrack%<room>%<track_id>%``."""

    track_id: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("savemymusictrack", self.room_id, self.track_id)


class GetLikeCountForTrackPacket(XtPacket):
    """Like count: ``%xt%getlikecountfortrack%<room>%<owner>%<wire_id>%<likes>%``."""

    owner_id: int
    track_wire_id: str
    likes: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return (
            "getlikecountfortrack",
            self.room_id,
            self.owner_id,
            self.track_wire_id,
            self.likes,
        )


class ShareMyMusicTrackPacket(XtPacket):
    """Share toggle ack: ``%xt%sharemymusictrack%<room>%1%``."""

    success: int = 1
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("sharemymusictrack", self.room_id, self.success)


class DeleteTrackPacket(XtPacket):
    """Delete ack: ``%xt%deletetrack%<room>%1%``."""

    success: int = 1
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("deletetrack", self.room_id, self.success)


class CanLikeTrackPacket(XtPacket):
    """Can-like: ``%xt%canliketrack%<room>%<track_id>%<allowed>%``."""

    track_id: int
    allowed: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("canliketrack", self.room_id, self.track_id, self.allowed)


class LikeTrackPacket(XtPacket):
    """Like broadcast: ``%xt%liketrack%<room>%<owner>%<track_id>%<likes>%``."""

    owner_id: int
    track_id: int
    likes: int
    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("liketrack", self.room_id, self.owner_id, self.track_id, self.likes)


# --- Dual-form helper for category#handler opcodes ---


class DualXtPacket(XtPacket):
    """Generic ``%xt%<category>%<handler>%<room>%...%`` builder for outbound dual XT."""

    category: XtCategory | str
    handler: XtAction | str
    room_id: int
    args: tuple[object, ...] = ()

    def parts(self) -> tuple[object, ...]:
        category = self.category.value if isinstance(self.category, XtCategory) else self.category
        handler = self.handler.value if isinstance(self.handler, XtAction) else self.handler
        return (category, handler, self.room_id, *self.args)
