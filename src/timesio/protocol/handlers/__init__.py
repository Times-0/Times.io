"""World handler mounts — manual ``include_router``, no auto-discovery."""

from __future__ import annotations

from timesio.protocol.handlers.buddy import (
    BuddyAcceptBody,
    BuddyFindBody,
    BuddyRemoveBody,
    BuddyRequestBody,
    buddy_router,
)
from timesio.protocol.handlers.epf import (
    AddEpfItemBody,
    CheckEpfMedalBody,
    CompleteSpyDrillBody,
    GrantEpfRewardBody,
    SetFieldOpStatusBody,
    epf_router,
)
from timesio.protocol.handlers.game import (
    GameOverBody,
    JoinArcadeGameBody,
    game_over,
    join_arcade_game,
    leave_arcade_game,
)
from timesio.protocol.handlers.igloo import (
    AddFloorBody,
    AddFurnitureBody,
    AddIglooTypeBody,
    AddLocationBody,
    GetIglooDetailsBody,
    igloo_router,
)
from timesio.protocol.handlers.ignore import (
    AddIgnoreBody,
    RemoveIgnoreBody,
    ignore_router,
)
from timesio.protocol.handlers.inventory import AddItemBody, inventory_router
from timesio.protocol.handlers.join import (
    JoinPlayerBody,
    JoinRoomBody,
    JoinServerBody,
    get_joined_igloo,
    get_room_synced,
    join_player,
    join_router,
)
from timesio.protocol.handlers.jump import ServerJumpBody, jump_router, server_jump
from timesio.protocol.handlers.mail import (
    DeleteMailBody,
    DeleteMailFromPlayerBody,
    SendMailBody,
    mail_router,
)
from timesio.protocol.handlers.message import SendMessageBody, message_router, send_message
from timesio.protocol.handlers.moderation import KickBody, MuteBody, moderation_router
from timesio.protocol.handlers.musictrack import (
    CanLikeTrackBody,
    DeleteTrackBody,
    LoadMusicTrackBody,
    SaveMyMusicTrackBody,
    ShareMyMusicTrackBody,
    musictrack_router,
)
from timesio.protocol.handlers.ninja import (
    GetCardJitsuMatBody,
    GetNinjaRanksBody,
    ninja_router,
)
from timesio.protocol.handlers.party import (
    CommunicatorMessageViewedBody,
    MessageViewedBody,
    QuestTaskCompleteBody,
    QuestTaskUpdateBody,
    party_router,
)
from timesio.protocol.handlers.puffle import (
    AdoptPuffleBody,
    CareItemIdBody,
    CheckPuffleNameBody,
    DeliverCareItemBody,
    GetPlayerPufflesBody,
    MovePuffleBody,
    PuffleFrameBody,
    PuffleIdBody,
    PuffleSwapBody,
    PuffleTrickBody,
    TreatPuffleBody,
    UpdatePuffleHatBody,
    WalkPuffleBody,
    puffle_router,
)
from timesio.protocol.handlers.redeem import (
    RedeemCatalogCartBody,
    RedeemCodeBody,
    redeem_router,
)
from timesio.protocol.handlers.refresh import get_coins, refresh_router
from timesio.protocol.handlers.setting import EquipItemBody, setting_router
from timesio.protocol.handlers.stamp import (
    EarnStampBody,
    GetPlayerStampsBody,
    GetStampBookCoverBody,
    stamp_router,
)
from timesio.protocol.handlers.table import JoinTableBody, table_router
from timesio.protocol.handlers.toy import AddToyBody, toy_router
from timesio.protocol.handlers.transform import (
    SetPlayerTransformationBody,
    transform_router,
)
from timesio.protocol.handlers.user import (
    FollowPathBody,
    HeartbeatBody,
    SendActionBody,
    SendEmoteBody,
    SendFrameBody,
    SendJokeBody,
    SendMascotMessageBody,
    SendPositionBody,
    SendSafeBody,
    SendSnowballBody,
    SendStageLineBody,
    SendTourGuideBody,
    user_router,
)
from timesio.protocol.handlers.waddle import (
    GetWaddleBody,
    JoinWaddleBody,
    SendMoveBody,
    waddle_router,
)
from timesio.protocol.handlers.waddle_game import JoinGameBody, waddle_game_router
from timesio.protocol.router import PacketRouter


def build_world_router() -> PacketRouter:
    """Compose the world gateway router from category routers (explicit mounts)."""
    world_router = PacketRouter()
    world_router.include_router(join_router)
    world_router.include_router(user_router)
    world_router.include_router(message_router)
    world_router.include_router(waddle_router)
    world_router.include_router(waddle_game_router)
    world_router.include_router(table_router)
    world_router.include_router(moderation_router)
    world_router.include_router(refresh_router)
    world_router.include_router(redeem_router)
    world_router.include_router(puffle_router)
    world_router.include_router(igloo_router)
    world_router.include_router(inventory_router)
    world_router.include_router(setting_router)
    world_router.include_router(mail_router)
    world_router.include_router(buddy_router)
    world_router.include_router(ignore_router)
    world_router.include_router(stamp_router)
    world_router.include_router(epf_router)
    world_router.include_router(toy_router)
    world_router.include_router(ninja_router)
    world_router.include_router(jump_router)
    world_router.include_router(party_router)
    world_router.include_router(transform_router)
    world_router.include_router(musictrack_router)
    return world_router


__all__ = [
    "AddEpfItemBody",
    "AddFloorBody",
    "AddFurnitureBody",
    "AddIglooTypeBody",
    "AddIgnoreBody",
    "AddItemBody",
    "AddLocationBody",
    "AddToyBody",
    "AdoptPuffleBody",
    "BuddyAcceptBody",
    "BuddyFindBody",
    "BuddyRemoveBody",
    "BuddyRequestBody",
    "CanLikeTrackBody",
    "CareItemIdBody",
    "CheckEpfMedalBody",
    "CheckPuffleNameBody",
    "CommunicatorMessageViewedBody",
    "CompleteSpyDrillBody",
    "DeleteMailBody",
    "DeleteMailFromPlayerBody",
    "DeleteTrackBody",
    "DeliverCareItemBody",
    "EarnStampBody",
    "EquipItemBody",
    "FollowPathBody",
    "GameOverBody",
    "GetIglooDetailsBody",
    "GetCardJitsuMatBody",
    "GetNinjaRanksBody",
    "GetPlayerPufflesBody",
    "GetPlayerStampsBody",
    "GetStampBookCoverBody",
    "GetWaddleBody",
    "GrantEpfRewardBody",
    "HeartbeatBody",
    "JoinArcadeGameBody",
    "JoinGameBody",
    "JoinPlayerBody",
    "JoinRoomBody",
    "JoinServerBody",
    "JoinTableBody",
    "JoinWaddleBody",
    "KickBody",
    "LoadMusicTrackBody",
    "MessageViewedBody",
    "MovePuffleBody",
    "MuteBody",
    "PuffleFrameBody",
    "PuffleIdBody",
    "PuffleSwapBody",
    "PuffleTrickBody",
    "UpdatePuffleHatBody",
    "QuestTaskCompleteBody",
    "QuestTaskUpdateBody",
    "RedeemCatalogCartBody",
    "RedeemCodeBody",
    "RemoveIgnoreBody",
    "SaveMyMusicTrackBody",
    "SendActionBody",
    "SendEmoteBody",
    "SendFrameBody",
    "SendJokeBody",
    "SendMailBody",
    "SendMascotMessageBody",
    "SendMessageBody",
    "SendMoveBody",
    "SendPositionBody",
    "SendSafeBody",
    "SendSnowballBody",
    "SendStageLineBody",
    "SendTourGuideBody",
    "ServerJumpBody",
    "SetFieldOpStatusBody",
    "SetPlayerTransformationBody",
    "ShareMyMusicTrackBody",
    "TreatPuffleBody",
    "WalkPuffleBody",
    "buddy_router",
    "build_world_router",
    "epf_router",
    "game_over",
    "get_coins",
    "get_joined_igloo",
    "get_room_synced",
    "ignore_router",
    "igloo_router",
    "inventory_router",
    "join_arcade_game",
    "join_player",
    "join_router",
    "jump_router",
    "leave_arcade_game",
    "mail_router",
    "message_router",
    "moderation_router",
    "musictrack_router",
    "ninja_router",
    "party_router",
    "puffle_router",
    "redeem_router",
    "refresh_router",
    "send_message",
    "server_jump",
    "setting_router",
    "stamp_router",
    "table_router",
    "toy_router",
    "transform_router",
    "user_router",
    "waddle_game_router",
    "waddle_router",
]
