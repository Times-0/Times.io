"""OOP XT packet encode shapes (no domain f-strings)."""

from __future__ import annotations

from timesio.enums import (
    BuddyAction,
    Capability,
    EpfAction,
    IgnoreAction,
    InventoryAction,
    JoinAction,
    MailAction,
    MailSendStatus,
    MessageAction,
    ModerationToolAction,
    ModeratorLevel,
    NinjaAction,
    PartyAction,
    PuffleAction,
    RedeemAction,
    RefreshAction,
    SettingAction,
    TableAction,
    ToyAction,
    TransformAction,
    UserAction,
    WaddleAction,
    WaddleGameAction,
    XtCategory,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.packets import (
    AddEpfItemPacket,
    AddIgnorePacket,
    AddItemPacket,
    AddPlayerPacket,
    AddPuffleCareItemPacket,
    AddToyPacket,
    AwardNinjaBeltPacket,
    BuddyAcceptPacket,
    BuddyFindPacket,
    BuddyRequestPacket,
    CardJitsuFireGameMovePacket,
    CardJitsuWaterGameMovePacket,
    CardMatchOverPacket,
    CareItemDeliveredPacket,
    CheckEpfMedalPacket,
    CheckPuffleNamePacket,
    CheckPuffleNameShortPacket,
    CloseCardGamePacket,
    CloseTableGamePacket,
    DeleteMailFromPlayerPacket,
    DualXtPacket,
    ErrorPacket,
    FollowPathPacket,
    GameMovePacket,
    GameOverPacket,
    GameStatePacket,
    GetAgentPointsPacket,
    GetAgentStatusPacket,
    GetBuddiesPacket,
    GetCoinsPacket,
    GetEpfMessagesPacket,
    GetFieldOpStatusPacket,
    GetFireLevelPacket,
    GetIgnoreListPacket,
    GetInventoryPacket,
    GetMailPacket,
    GetMyPuffleStatsPacket,
    GetNinjaCardsPacket,
    GetNinjaLevelPacket,
    GetNinjaRanksPacket,
    GetPlayerStampsPacket,
    GetPuffleCareItemsPacket,
    GetPuffleHandlerPacket,
    GetSnowLevelPacket,
    GetSpyDrillsPacket,
    GetStampBookCoverPacket,
    GetTablesPacket,
    GetWaterLevelPacket,
    HeartbeatPacket,
    JoinCardGameSeatPacket,
    JoinCardMatchmakingPacket,
    JoinGamePacket,
    JoinRedeemPacket,
    JoinRoomPacket,
    JoinServerPacket,
    JoinSledGamePacket,
    JoinTableGamePacket,
    JoinTablePacket,
    JoinWaddlePacket,
    LeaveTablePacket,
    LeaveWaddlePacket,
    LoadPlayerPacket,
    LoginSuccessPacket,
    MailReceivedPacket,
    MultiplayerSessionKeyPacket,
    PartyCookiePacket,
    PartyQuestUpdatePacket,
    PuffleTrickPacket,
    RedeemCatalogCartPacket,
    RedeemCatalogPreviewPacket,
    RedeemCodePacket,
    RemoveBuddyPacket,
    RemoveIgnorePacket,
    RemovePlayerPacket,
    RemoveToyPacket,
    SendActionPacket,
    SendEmotePacket,
    SendFramePacket,
    SendJokePacket,
    SendMailPacket,
    SendMascotMessagePacket,
    SendMessagePacket,
    SendPositionPacket,
    SendSafePacket,
    SendSnowballPacket,
    SendStageLinePacket,
    SendTourGuidePacket,
    SetAgentStatusPacket,
    SetFieldOpStatusPacket,
    SetPlayerTransformationPacket,
    SetStampBookCoverPacket,
    SpyPhonePacket,
    StartCardGamePacket,
    StartCardJitsuFireMatchPacket,
    StartCardJitsuWaterMatchPacket,
    StartCardMatchPacket,
    StartMailPacket,
    StartTableGamePacket,
    StartWaddlePacket,
    TickCardMatchmakingPacket,
    UpdateCardGamePacket,
    UpdatePlayerClothingPacket,
    UpdateSledGamePacket,
    UpdateTableGamePacket,
    UpdateTablePacket,
    UpdateWaddlePacket,
)


def test_join_room_add_remove_error_encode() -> None:
    join_room = JoinRoomPacket(room_id=1, ext_id=100, occupants="1|nick")
    assert join_room.encode() == "%xt%jr%1%100%1|nick%"
    assert decode_packet(join_room.encode()).action == "jr"

    add_player = AddPlayerPacket(room_id=1, player_string="1|nick")
    assert add_player.encode() == "%xt%ap%1%1|nick%"

    remove_player = RemovePlayerPacket(room_id=1, penguin_id=42)
    assert remove_player.encode() == "%xt%rp%1%42%"

    err = ErrorPacket(code=210, room_id=5)
    assert err.encode() == "%xt%e%5%210%"


def test_join_server_spine_packets() -> None:
    assert JoinServerPacket(penguin_id=7).encode() == "%xt%js%-1%7%0%0%"
    assert (
        JoinServerPacket(
            penguin_id=7,
            moderator=ModeratorLevel.MODERATOR,
        ).encode()
        == "%xt%js%-1%7%0%1%"
    )
    assert GetPlayerStampsPacket(penguin_id=7).encode() == "%xt%gps%-1%7%%"
    assert (
        GetPlayerStampsPacket(penguin_id=7, stamp_ids=(14, 22)).encode()
        == "%xt%gps%-1%7%14|22%"
    )
    assert GetStampBookCoverPacket().encode() == "%xt%gsbcd%-1%1%1%0%1%"
    assert SetStampBookCoverPacket().encode() == "%xt%ssbcd%-1%success%"
    load_player = LoadPlayerPacket(player_string="7|seven", penguin_id=7)
    assert load_player.encode() == "%xt%lp%-1%7|seven%7%0%0%0%0%0%0%"
    assert HeartbeatPacket(room_id=3).encode() == "%xt%h%3%"
    login = LoginSuccessPacket(
        penguin_id=1,
        confirm_token="c",
        world_bars="1,Times,127.0.0.1,9875,0",
        capability=Capability.AS2,
    )
    assert login.encode().startswith("%xt%l%-1%1%c%")


def test_dual_xt_packet() -> None:
    wire = DualXtPacket(category="u", handler="sp", room_id=1, args=(10, 20)).encode()
    assert wire == "%xt%u%sp%1%10%20%"
    pkt = decode_packet(wire)
    assert pkt.action == "u#sp"
    assert pkt.args == ("10", "20")

    typed = DualXtPacket(
        category=XtCategory.USER,
        handler=UserAction.SEND_POSITION,
        room_id=1,
        args=(10, 20),
    ).encode()
    assert typed == "%xt%u%sp%1%10%20%"


def test_user_action_broadcast_packets() -> None:
    assert (
        SendPositionPacket(room_id=1, penguin_id=7, x=10, y=20).encode()
        == "%xt%sp%1%7%10%20%"
    )
    assert SendFramePacket(room_id=1, penguin_id=7, frame=5).encode() == "%xt%sf%1%7%5%"
    assert (
        SendActionPacket(room_id=1, penguin_id=7, action_id=3).encode() == "%xt%sa%1%7%3%"
    )
    assert (
        SendEmotePacket(room_id=1, penguin_id=7, emote_id=12).encode() == "%xt%se%1%7%12%"
    )
    assert SendSafePacket(room_id=1, penguin_id=7, safe_id=4).encode() == "%xt%ss%1%7%4%"
    assert (
        SendSnowballPacket(room_id=1, penguin_id=7, x=8, y=9).encode() == "%xt%sb%1%7%8%9%"
    )
    assert (
        SendMascotMessagePacket(room_id=1, penguin_id=7, message_id=42).encode()
        == "%xt%sma%1%7%42%"
    )
    assert SendJokePacket(room_id=1, penguin_id=7, joke_id=3).encode() == "%xt%sj%1%7%3%"
    assert (
        SendStageLinePacket(room_id=1, penguin_id=7, line_id=4).encode()
        == "%xt%sl%1%7%4%"
    )
    assert (
        SendTourGuidePacket(room_id=1, penguin_id=7, message_id=5).encode()
        == "%xt%sg%1%7%5%"
    )
    assert (
        FollowPathPacket(room_id=1, penguin_id=7, path_id=6).encode()
        == "%xt%followpath%1%7%6%"
    )
    assert (
        SendMessagePacket(room_id=1, penguin_id=7, message=r"hi\|there").encode()
        == r"%xt%sm%1%7%hi\|there%"
    )
    dual_chat = DualXtPacket(
        category=XtCategory.MESSAGE,
        handler=MessageAction.SEND_MESSAGE,
        room_id=1,
        args=(7, "yo"),
    ).encode()
    assert dual_chat == "%xt%m%sm%1%7%yo%"


def test_get_coins_and_moderation_dual_packets() -> None:
    assert GetCoinsPacket(coins=250, room_id=1).encode() == "%xt%gtc%1%250%"
    assert GetCoinsPacket(coins=0).encode() == "%xt%gtc%-1%0%"
    dual_kick = DualXtPacket(
        category=XtCategory.MODERATION,
        handler=ModerationToolAction.KICK,
        room_id=1,
        args=(42,),
    ).encode()
    assert dual_kick == "%xt%o%k%1%42%"
    dual_gtc = DualXtPacket(
        category=XtCategory.REFRESH,
        handler=RefreshAction.GET_COINS,
        room_id=-1,
        args=(),
    ).encode()
    assert dual_gtc == "%xt%r%gtc%-1%"
    pkt = decode_packet(dual_kick)
    assert pkt.action == "o#k"
    assert pkt.args == ("42",)


def test_inventory_and_clothing_packets() -> None:
    assert GetInventoryPacket(item_ids=(1, 413), room_id=2).encode() == "%xt%gi%2%1%413%"
    assert AddItemPacket(item_id=413, coins=50, room_id=2).encode() == "%xt%ai%2%413%50%"
    assert (
        UpdatePlayerClothingPacket(
            action=SettingAction.UPDATE_COLOR,
            penguin_id=9,
            item_id=1,
            room_id=2,
        ).encode()
        == "%xt%upc%2%9%1%"
    )
    dual_gi = DualXtPacket(
        category=XtCategory.INVENTORY,
        handler=InventoryAction.GET_INVENTORY,
        room_id=-1,
        args=(),
    ).encode()
    assert dual_gi == "%xt%i%gi%-1%"
    dual_upc = DualXtPacket(
        category=XtCategory.SETTING,
        handler=SettingAction.UPDATE_HEAD,
        room_id=1,
        args=(413,),
    ).encode()
    assert dual_upc == "%xt%s%uph%1%413%"
    pkt = decode_packet(dual_upc)
    assert pkt.action == "s#uph"
    assert pkt.args == ("413",)


def test_mail_postcard_packets() -> None:
    assert StartMailPacket(unread=2, total=5, room_id=1).encode() == "%xt%mst%1%2%5%"
    assert GetMailPacket(rows=("a|1|2||3|4|0",), room_id=-1).encode() == (
        "%xt%mg%-1%a|1|2||3|4|0%"
    )
    assert (
        SendMailPacket(coins=90, status=MailSendStatus.OK, room_id=2).encode()
        == "%xt%ms%2%90%1%"
    )
    assert (
        MailReceivedPacket(
            sender_nickname="sys",
            sender_id=0,
            postcard_type_id=110,
            details="puffle",
            sent_at=50,
            mail_id=9,
            room_id=-1,
        ).encode()
        == "%xt%mr%-1%sys%0%110%puffle%50%9%"
    )
    assert DeleteMailFromPlayerPacket(remaining=0, room_id=3).encode() == "%xt%mdp%3%0%"
    dual = DualXtPacket(
        category=XtCategory.MAIL,
        handler=MailAction.SEND_MAIL,
        room_id=-1,
        args=(2, 1),
    ).encode()
    assert dual == "%xt%l%ms%-1%2%1%"
    pkt = decode_packet(dual)
    assert pkt.action == "l#ms"
    assert pkt.args == ("2", "1")


def test_buddy_list_packets() -> None:
    assert GetBuddiesPacket(rows=(), room_id=-1).encode() == "%xt%gb%-1%"
    assert GetBuddiesPacket(rows=("2|bob|1", "3|cara|0"), room_id=1).encode() == (
        "%xt%gb%1%2|bob|1%3|cara|0%"
    )
    assert BuddyFindPacket(place_ext_id=110, room_id=4).encode() == "%xt%bf%4%110%"
    assert (
        BuddyRequestPacket(penguin_id=1, nickname="alice", room_id=-1).encode()
        == "%xt%br%-1%1%alice%"
    )
    assert (
        BuddyAcceptPacket(buddy_id=2, nickname="bob", online=1, room_id=3).encode()
        == "%xt%ba%3%2%bob%1%"
    )
    assert RemoveBuddyPacket(buddy_id=2, room_id=-1).encode() == "%xt%rb%-1%2%"
    dual = DualXtPacket(
        category=XtCategory.BUDDY,
        handler=BuddyAction.BUDDY_REQUEST,
        room_id=-1,
        args=(2,),
    ).encode()
    assert dual == "%xt%b%br%-1%2%"
    pkt = decode_packet(dual)
    assert pkt.action == "b#br"
    assert pkt.args == ("2",)


def test_ignore_list_packets() -> None:
    assert GetIgnoreListPacket(rows=(), room_id=-1).encode() == "%xt%gn%-1%"
    assert GetIgnoreListPacket(rows=("2|bob", "3|cara"), room_id=1).encode() == (
        "%xt%gn%1%2|bob%3|cara%"
    )
    assert (
        AddIgnorePacket(ignored_id=2, nickname="bob", room_id=4).encode()
        == "%xt%an%4%2%bob%"
    )
    assert RemoveIgnorePacket(ignored_id=2, room_id=-1).encode() == "%xt%rn%-1%2%"
    dual = DualXtPacket(
        category=XtCategory.IGNORE,
        handler=IgnoreAction.ADD_IGNORE,
        room_id=-1,
        args=(2,),
    ).encode()
    assert dual == "%xt%n%an%-1%2%"
    pkt = decode_packet(dual)
    assert pkt.action == "n#an"
    assert pkt.args == ("2",)


def test_waddle_and_match_packets() -> None:
    assert JoinWaddlePacket(room_id=1, waddle_id=7).encode() == "%xt%jw%1%7%"
    assert LeaveWaddlePacket(room_id=1, waddle_id=7).encode() == "%xt%lw%1%7%"
    assert (
        UpdateWaddlePacket(room_id=1, waddle_id=7, seats=("1", "0")).encode()
        == "%xt%uw%1%7%1%0%"
    )
    assert StartWaddlePacket(room_id=1, waddle_id=7).encode() == "%xt%sw%1%7%"
    assert StartWaddlePacket(room_id=999, waddle_id=102, seat_count=2).encode() == (
        "%xt%sw%999%102%2%"
    )
    assert GameStatePacket(room_id=900, state=(0, -1, 3, 2)).encode() == "%xt%gz%900%0%-1%3%2%"
    assert GameMovePacket(room_id=900, seat_index=0, move=3).encode() == "%xt%zm%900%0%3%"
    assert GameOverPacket(room_id=900, coins=12).encode() == "%xt%zo%900%12%"
    assert (
        GameOverPacket(
            room_id=901,
            coins=6,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
        == "%xt%zo%901%6%%0%0%0%"
    )
    assert JoinGamePacket(room_id=1, ext_id=900).encode() == "%xt%jx%1%900%"

    dual = DualXtPacket(
        category=XtCategory.WADDLE,
        handler=WaddleAction.JOIN_WADDLE,
        room_id=1,
        args=(7,),
    ).encode()
    assert dual == "%xt%z%jw%1%7%"
    pkt = decode_packet(dual)
    assert pkt.action == "z#jw"
    assert pkt.args == ("7",)

    join_game = DualXtPacket(
        category=XtCategory.WADDLE_GAME,
        handler=WaddleGameAction.JOIN_GAME,
        room_id=-1,
        args=(100, 1),
    ).encode()
    assert join_game == "%xt%w%jx%-1%100%1%"
    jx_pkt = decode_packet(join_game)
    assert jx_pkt.action == "w#jx"
    assert jx_pkt.args == ("100", "1")

    arcade_join = DualXtPacket(
        category=XtCategory.JOIN,
        handler=JoinAction.JOIN_GAME,
        room_id=-1,
        args=(905,),
    ).encode()
    assert arcade_join == "%xt%j%jg%-1%905%"
    jg_pkt = decode_packet(arcade_join)
    assert jg_pkt.action == "j#jg"
    assert jg_pkt.args == ("905",)

    leave_game = DualXtPacket(
        category=XtCategory.WADDLE,
        handler=WaddleAction.LEAVE_GAME,
        room_id=-1,
        args=(),
    ).encode()
    assert leave_game == "%xt%z%lz%-1%"
    lz_pkt = decode_packet(leave_game)
    assert lz_pkt.action == "z#lz"


def test_table_seat_packets() -> None:
    assert JoinTablePacket(room_id=2, table_id=1, seat=1).encode() == "%xt%jt%2%1%1%"
    assert LeaveTablePacket(room_id=2).encode() == "%xt%lt%2%"
    assert UpdateTablePacket(room_id=2, table_id=1, player_count=2).encode() == (
        "%xt%ut%2%1%2%"
    )
    assert GetTablesPacket(room_id=2, entries=("1|one,two", "2|")).encode() == (
        "%xt%gt%2%1|one,two%2|%"
    )
    assert GetTablesPacket(room_id=2, entries=()).encode() == "%xt%gt%2%"
    assert JoinTableGamePacket(seat_index=0).encode() == "%xt%jz%0%"
    assert UpdateTableGamePacket(seat_index=0, nickname="one").encode() == "%xt%uz%0%one%"
    assert StartTableGamePacket(game_name="FindFour").encode() == "%xt%sz%FindFour%"
    assert CloseTableGamePacket(nickname="one").encode() == "%xt%cz%one%"
    assert JoinSledGamePacket(
        seat_index=0,
        nickname="Hero",
        color=14,
        tube=5021,
    ).encode() == "%xt%jz%0%Hero%14%5021%"
    assert UpdateSledGamePacket(players=("Hero|14|0|Hero",)).encode() == (
        "%xt%uz%1%Hero|14|0|Hero%"
    )
    assert StartTableGamePacket(game_name="Sled").encode() == "%xt%sz%Sled%"
    assert GameMovePacket(room_id=2, seat_index=0, move=(3, 5)).encode() == (
        "%xt%zm%2%0%3%5%"
    )

    dual = DualXtPacket(
        category=XtCategory.TABLE,
        handler=TableAction.JOIN_TABLE,
        room_id=2,
        args=(1,),
    ).encode()
    assert dual == "%xt%a%jt%2%1%"
    pkt = decode_packet(dual)
    assert pkt.action == "a#jt"
    assert pkt.args == ("1",)

    jz = DualXtPacket(
        category=XtCategory.WADDLE,
        handler=WaddleAction.JOIN_TABLE_GAME,
        room_id=-1,
        args=(),
    ).encode()
    assert jz == "%xt%z%jz%-1%"
    jz_pkt = decode_packet(jz)
    assert jz_pkt.action == "z#jz"


def test_epf_spy_phone_packets() -> None:
    assert GetAgentStatusPacket(is_agent=0).encode() == "%xt%epfga%-1%0%"
    assert SetAgentStatusPacket(is_agent=1, room_id=2).encode() == "%xt%epfsa%2%1%"
    assert GetAgentPointsPacket(career_medals=10, agent_medals=4).encode() == (
        "%xt%epfgr%-1%10%4%"
    )
    assert GetFieldOpStatusPacket(status=1).encode() == "%xt%epfgf%-1%1%"
    assert SetFieldOpStatusPacket(status=2).encode() == "%xt%epfsf%-1%2%"
    assert AddEpfItemPacket(agent_medals=7).encode() == "%xt%epfai%-1%7%"
    assert GetEpfMessagesPacket(has_unread=1, messages=("a|1|2", "b|3|4")).encode() == (
        "%xt%epfgm%-1%1%a|1|2%b|3|4%"
    )
    assert SpyPhonePacket(ready=1).encode() == "%xt%spy%-1%1%"
    assert GetSpyDrillsPacket(drills_token="2,5,9", difficulty=3).encode() == (
        "%xt%zr%-1%2,5,9%3%"
    )
    assert CheckEpfMedalPacket(code="nem", stamp_id=14).encode() == (
        "%xt%epfsf%-1%nem%14%"
    )
    dual = DualXtPacket(
        category=XtCategory.EPF,
        handler=EpfAction.GET_AGENT_STATUS,
        room_id=-1,
        args=(),
    ).encode()
    assert dual == "%xt%f%epfga%-1%"
    pkt = decode_packet(dual)
    assert pkt.action == "f#epfga"


def test_toy_bag_packets() -> None:
    assert AddToyPacket(penguin_id=9, toy_id=15007, room_id=1).encode() == (
        "%xt%at%1%9%15007%"
    )
    assert RemoveToyPacket(penguin_id=9, room_id=1).encode() == "%xt%rt%1%9%"
    dual = DualXtPacket(
        category=XtCategory.TOY,
        handler=ToyAction.ADD_TOY,
        room_id=1,
        args=(15007,),
    ).encode()
    assert dual == "%xt%t%at%1%15007%"
    pkt = decode_packet(dual)
    assert pkt.action == "t#at"
    assert pkt.args == ("15007",)


def test_redeem_code_packets() -> None:
    assert JoinRedeemPacket(redeemed_books="7,23", is_member=1).encode() == (
        "%xt%rjs%-1%7,23%timesio%1%"
    )
    assert RedeemCodePacket(code_type="STANDARD", awards="100", coins=50).encode() == (
        "%xt%rsc%-1%STANDARD%100%50%"
    )
    assert RedeemCatalogPreviewPacket(
        unlock_count=3,
        owned_ids="100",
        has_awards=1,
        awards="item100,1",
    ).encode() == ("%xt%rsc%-1%treasurebook%3%100%0%0%1%item100,1%")
    assert RedeemCatalogCartPacket(awards="300", coins=500).encode() == (
        "%xt%rscrt%-1%300%500%"
    )
    dual = DualXtPacket(
        category=XtCategory.REDEEM,
        handler=RedeemAction.REDEEM_CODE,
        room_id=-1,
        args=("FREEHAT",),
    ).encode()
    assert dual == "%xt%red%rsc%-1%FREEHAT%"
    pkt = decode_packet(dual)
    assert pkt.action == "red#rsc"
    assert pkt.args == ("FREEHAT",)


def test_ninja_sensei_entry_packets() -> None:
    assert GetNinjaRanksPacket(penguin_id=7, belt_rank=4, fire_rank=1).encode() == (
        "%xt%gnr%-1%7%4%1%0%0%"
    )
    assert GetNinjaLevelPacket(belt_rank=4, progress_percent=55).encode() == (
        "%xt%gnl%-1%4%55%10%"
    )
    assert GetNinjaCardsPacket(cards="15,2|23,1").encode() == "%xt%gcd%-1%15,2|23,1%"
    assert GetFireLevelPacket(fire_rank=2, progress_percent=40).encode() == (
        "%xt%gfl%-1%2%40%5%"
    )
    assert GetWaterLevelPacket(water_rank=1, progress_percent=10).encode() == (
        "%xt%gwl%-1%1%10%5%"
    )
    assert GetSnowLevelPacket(snow_rank=3, snow_progress=7).encode() == (
        "%xt%gsl%-1%3%7%24%"
    )
    dual = DualXtPacket(
        category=XtCategory.NINJA,
        handler=NinjaAction.GET_NINJA_RANKS,
        room_id=-1,
        args=(7,),
    ).encode()
    assert dual == "%xt%ni%gnr%-1%7%"
    pkt = decode_packet(dual)
    assert pkt.action == "ni#gnr"
    assert pkt.args == ("7",)
    # Category token is two letters — must not decode as ignore ``n#``.
    ignoreish = decode_packet("%xt%n%gn%-1%")
    assert ignoreish.action == "n#gn"


def test_card_jitsu_mat_packets() -> None:
    assert JoinCardMatchmakingPacket(nickname="Hero").encode() == "%xt%jmm%Hero%"
    assert TickCardMatchmakingPacket(tick=10, nicknames=("A",)).encode() == (
        "%xt%tmm%10%A%"
    )
    assert StartCardMatchPacket(
        room_ext_id=998,
        waddle_id=42,
        seat_count=2,
        tick=0,
        roster=("A|1", "B|2"),
    ).encode() == "%xt%scard%998%42%2%0%A|1%B|2%"
    assert StartCardJitsuFireMatchPacket(
        waddle_id=400,
        arena_ext_id=997,
        stamp_room_ext_id=-997,
        mode=2,
        colors=(1, 2),
        belts=(4, 0),
        penguin_ids=(7, 8),
    ).encode() == "%xt%cjms%400%997%-997%2%1%2%4%0%7%8%"
    assert CardJitsuFireGameMovePacket(
        subtoken="is",
        args=(0, 3),
    ).encode() == "%xt%zm%is%0%3%"
    assert CardJitsuFireGameMovePacket(
        subtoken="rb",
        args=("0,1", "1,2", "6,5", "3,1", "bt,f", "1,2,3,4,5", "0,0"),
    ).encode() == "%xt%zm%rb%0,1%1,2%6,5%3,1%bt,f%1,2,3,4,5%0,0%"
    assert StartCardJitsuWaterMatchPacket(
        waddle_id=410,
        arena_ext_id=995,
        stamp_room_ext_id=-995,
        mode=2,
        colors=(1, 2),
        belts=(4, 0),
        penguin_ids=(7, 8),
    ).encode() == "%xt%cjms%410%995%-995%2%1%2%4%0%7%8%"
    assert CardJitsuWaterGameMovePacket(
        tokens=("pm", "0-21"),
    ).encode() == "%xt%zm%pm&0-21%"
    assert CardJitsuWaterGameMovePacket(
        tokens=("pt", 1, "0-22", "22-3-0"),
    ).encode() == "%xt%zm%pt&1&0-22&22-3-0%"
    assert MultiplayerSessionKeyPacket(
        room_id=996,
        session_key="abc-def",
        mode="smart",
    ).encode() == "%xt%mpsk%996%abc-def%smart%"
    assert UpdateCardGamePacket(players=("0|Sensei|14|10", "1|Hero|1|4")).encode() == (
        "%xt%uz%0|Sensei|14|10%1|Hero|1|4%"
    )
    assert StartCardGamePacket().encode() == "%xt%sz%"
    assert JoinCardGameSeatPacket(
        seat_index=1,
        nickname="Hero",
        color=1,
        belt_rank=4,
    ).encode() == "%xt%jz%1%Hero%1%4%"
    assert CloseCardGamePacket(nickname="Hero").encode() == "%xt%cz%Hero%"
    assert CardMatchOverPacket(winner_seat=0, winning_card_ids=(1, 2, 3)).encode() == (
        "%xt%czo%0%0%1%2%3%"
    )
    assert AwardNinjaBeltPacket(belt_rank=5).encode() == "%xt%cza%5%"
    dual = DualXtPacket(
        category=XtCategory.WADDLE,
        handler=WaddleAction.JOIN_CARD_MATCHMAKING,
        room_id=-1,
        args=(),
    ).encode()
    assert dual == "%xt%z%jmm%-1%"
    assert decode_packet(dual).action == "z#jmm"


def test_party_cookie_packets() -> None:
    cookie_json = (
        '{"msgViewedArray":[0,0,0,0,0,0,0,0,0,0],'
        '"communicatorMsgArray":[0,0,0,0,0],'
        '"questTaskStatus":[0,0,0,0,0,0,0,0,0,0]}'
    )
    assert PartyCookiePacket(cookie_json=cookie_json).encode() == (
        f"%xt%partycookie%-1%{cookie_json}%"
    )
    assert PartyQuestUpdatePacket(coins=42, room_id=2).encode() == "%xt%qtupdate%2%42%"
    dual = DualXtPacket(
        category=XtCategory.PARTY,
        handler=PartyAction.GET_PARTY_COOKIE,
        room_id=-1,
        args=(),
    ).encode()
    assert dual == "%xt%party%partycookie%-1%"
    pkt = decode_packet(dual)
    assert pkt.action == "party#partycookie"
    qt = DualXtPacket(
        category=XtCategory.PARTY,
        handler=PartyAction.QUEST_TASK_UPDATE,
        room_id=-1,
        args=(5,),
    ).encode()
    assert qt == "%xt%party%qtupdate%-1%5%"
    qt_pkt = decode_packet(qt)
    assert qt_pkt.action == "party#qtupdate"
    assert qt_pkt.args == ("5",)


def test_player_transformation_packets() -> None:
    assert SetPlayerTransformationPacket(
        penguin_id=9,
        avatar_id=15,
        room_id=1,
    ).encode() == "%xt%spts%1%9%15%"
    dual = DualXtPacket(
        category=XtCategory.TRANSFORM,
        handler=TransformAction.SET_PLAYER_TRANSFORMATION,
        room_id=-1,
        args=(15,),
    ).encode()
    assert dual == "%xt%pt%spts%-1%15%"
    pkt = decode_packet(dual)
    assert pkt.action == "pt#spts"
    assert pkt.args == ("15",)


def test_sound_studio_music_track_packets() -> None:
    from timesio.enums import MusicTrackAction
    from timesio.protocol.packets import (
        BroadcastingMusicTracksPacket,
        CanLikeTrackPacket,
        DeleteTrackPacket,
        GetLikeCountForTrackPacket,
        GetMyMusicTracksPacket,
        GetSharedMusicTracksPacket,
        LikeTrackPacket,
        LoadMusicTrackPacket,
        SaveMyMusicTrackPacket,
        ShareMyMusicTrackPacket,
    )

    assert GetMyMusicTracksPacket(track_count=1, tracks="100001|Beat|0|0").encode() == (
        "%xt%getmymusictracks%-1%1%100001|Beat|0|0%"
    )
    assert GetSharedMusicTracksPacket().encode() == "%xt%getsharedmusictracks%-1%0%%"
    assert SaveMyMusicTrackPacket(track_id=3).encode() == "%xt%savemymusictrack%-1%3%"
    assert ShareMyMusicTrackPacket().encode() == "%xt%sharemymusictrack%-1%1%"
    assert DeleteTrackPacket().encode() == "%xt%deletetrack%-1%1%"
    assert CanLikeTrackPacket(track_id=3, allowed=0).encode() == (
        "%xt%canliketrack%-1%3%0%"
    )
    assert LikeTrackPacket(owner_id=1, track_id=3, likes=2, room_id=6).encode() == (
        "%xt%liketrack%6%1%3%2%"
    )
    assert BroadcastingMusicTracksPacket().encode() == (
        "%xt%broadcastingmusictracks%-1%0%-1%%"
    )
    assert GetLikeCountForTrackPacket(
        owner_id=1,
        track_wire_id="100001",
        likes=4,
    ).encode() == "%xt%getlikecountfortrack%-1%1%100001%4%"
    assert LoadMusicTrackPacket(
        track_id=1,
        name="Beat",
        sharing=1,
        pattern="pat",
        pattern_hash="hash",
        likes=2,
    ).encode() == "%xt%loadmusictrack%-1%1%Beat%1%pat%hash%2%"
    dual = DualXtPacket(
        category=XtCategory.MUSIC_TRACK,
        handler=MusicTrackAction.GET_MY_MUSIC_TRACKS,
        room_id=-1,
        args=(),
    ).encode()
    assert dual == "%xt%musictrack%getmymusictracks%-1%"
    pkt = decode_packet(dual)
    assert pkt.action == "musictrack#getmymusictracks"
    # Must not collide with chat ``m#``.
    chat = decode_packet("%xt%m%sm%-1%1%hi%")
    assert chat.action == "m#sm"


def test_puffle_dig_gold_backyard_packets() -> None:
    from timesio.protocol.packets import (
        CareStationMenuChoicePacket,
        CareStationMenuPacket,
        GetDigCooldownPacket,
        GoldNuggetCurrenciesPacket,
        GoldOberryPacket,
        NoDigPacket,
        PuffleDigPacket,
        PuffleSwapPacket,
        PuffleWalkSwapPacket,
        ReturnPufflePacket,
        RevealGoldPufflePacket,
        UpdatePuffleHatPacket,
    )

    assert GetDigCooldownPacket(seconds=12, room_id=1).encode() == "%xt%getdigcooldown%1%12%"
    assert (
        PuffleDigPacket(
            penguin_id=9,
            puffle_id=3,
            treasure_type=0,
            item_id=0,
            quantity=40,
            first_dig=1,
            room_id=2,
        ).encode()
        == "%xt%puffledig%2%9%3%0%0%40%1%"
    )
    assert NoDigPacket(penguin_id=9, room_id=2).encode() == "%xt%nodig%2%9%1%"
    assert (
        RevealGoldPufflePacket(penguin_id=9, room_id=1).encode()
        == "%xt%revealgoldpuffle%1%9%"
    )
    assert (
        GoldNuggetCurrenciesPacket(nuggets=4, room_id=1).encode()
        == "%xt%currencies%1%1|4%"
    )
    assert GoldOberryPacket(penguin_id=9, puffle_id=3, room_id=1).encode() == "%xt%oberry%1%9%3%"
    assert (
        PuffleSwapPacket(puffle_id=3, place="backyard", room_id=1).encode()
        == "%xt%puffleswap%1%3%backyard%"
    )
    assert (
        PuffleWalkSwapPacket(
            penguin_id=9,
            puffle_id=3,
            puffle_type_id=1,
            walked=1,
            hat=37,
            room_id=1,
        ).encode()
        == "%xt%pufflewalkswap%1%9%3%1%%1%37%"
    )
    assert ReturnPufflePacket(puffle_id=3, room_id=1).encode() == "%xt%prp%1%3%"
    assert UpdatePuffleHatPacket(puffle_id=3, hat_id=37, room_id=1).encode() == "%xt%puphi%1%3%37%"
    assert (
        CareStationMenuPacket(options=("1|2", "3"), room_id=1).encode()
        == "%xt%carestationmenu%1%1|2%3%"
    )
    assert (
        CareStationMenuChoicePacket(penguin_id=9, item_id=1, room_id=1).encode()
        == "%xt%carestationmenuchoice%1%9%1%"
    )
    dual = DualXtPacket(
        category=XtCategory.PUFFLE,
        handler=PuffleAction.PUFFLE_DIG_ON_COMMAND,
        room_id=1,
        args=(),
    ).encode()
    assert dual == "%xt%p%puffledigoncommand%1%"
    assert decode_packet(dual).action == "p#puffledigoncommand"


def test_puffle_care_ux_packets() -> None:
    assert (
        GetMyPuffleStatsPacket(stats="1|50|50|50|50", room_id=2).encode()
        == "%xt%pgmps%2%1|50|50|50|50%"
    )
    assert (
        GetPuffleCareItemsPacket(items=("1|2", "37|1"), room_id=1).encode()
        == "%xt%pgpi%1%1|2%37|1%"
    )
    assert (
        AddPuffleCareItemPacket(item_id=1, quantity=3, coins=90, room_id=1).encode()
        == "%xt%papi%1%1%3%90%"
    )
    assert (
        CareItemDeliveredPacket(
            penguin_id=7,
            delivery="3|65|55|50|55|0",
            room_id=1,
        ).encode()
        == "%xt%pcid%1%7%3|65|55|50|55|0%"
    )
    assert (
        CheckPuffleNamePacket(name="Fluffy", ok=1, room_id=-1).encode()
        == "%xt%checkpufflename%-1%Fluffy%1%"
    )
    assert (
        CheckPuffleNameShortPacket(name="x", ok=1, room_id=4).encode()
        == "%xt%pcn%4%x%1%"
    )
    assert GetPuffleHandlerPacket(enabled=1, room_id=1).encode() == "%xt%phg%1%1%"
    assert (
        PuffleTrickPacket(penguin_id=9, trick_id=2, room_id=1).encode()
        == "%xt%puffletrick%1%9%2%"
    )
    dual = DualXtPacket(
        category=XtCategory.PUFFLE,
        handler=PuffleAction.CARE_ITEM_DELIVERED,
        room_id=1,
        args=(3, 1),
    ).encode()
    assert dual == "%xt%p%pcid%1%3%1%"
    assert decode_packet(dual).action == "p#pcid"

