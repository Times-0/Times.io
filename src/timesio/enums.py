"""Centralized enumerations for Times.io (StrEnum / IntEnum / phase tags)."""

from __future__ import annotations

from enum import IntEnum, StrEnum


class ClientMode(StrEnum):
    CROSS = "cross"
    AS2 = "as2"
    AS3 = "as3"


class SyncMode(StrEnum):
    EVENTS = "events"
    DB_LISTEN = "db_listen"
    BOTH = "both"


class MigrationMode(StrEnum):
    """Timeline → Times.io offline migration CLI mode."""

    DRY_RUN = "dry_run"
    APPLY = "apply"


class MigrationEntity(StrEnum):
    """Registered migration entity keys (scaffold expands over time)."""

    PENGUINS = "penguins"
    INVENTORY = "inventory"
    ASSETS = "assets"
    IGLOO_HOMES = "igloo_homes"
    IGLOO_PLACEMENTS = "igloo_placements"
    FRIENDSHIPS = "friendships"
    AVATARS = "avatars"
    COINS = "coins"
    BANS = "bans"
    IGNORES = "ignores"
    FRIENDSHIP_REQUESTS = "friendship_requests"


class TimelineAssetKind(StrEnum):
    """Timeline ``assets.type`` codes (data oracle; not Times.io catalog kinds)."""

    IGLOO = "i"
    FURNITURE = "f"
    LOCATION = "l"
    FLOOR = "fl"


class Capability(StrEnum):
    AS2 = "as2"
    AS3 = "as3"


class ModeratorLevel(IntEnum):
    """Wire moderator field; stealth/mascot are special levels."""

    NONE = 0
    MODERATOR = 1
    STEALTH = 2
    MASCOT = 3


class RoomKind(StrEnum):
    PLACE = "place"
    ARCADE = "arcade"
    MATCH_ARENA = "match_arena"
    IGLOO = "igloo"


class IglooPlaceType(StrEnum):
    """Live igloo instance subtype for ``j#jp`` (igloo shell vs backyard)."""

    IGLOO = "igloo"
    BACKYARD = "backyard"


class MatchKind(StrEnum):
    WADDLE = "waddle"
    TABLE = "table"
    SOLO_SCORE = "solo_score"


class MatchRulesKey(StrEnum):
    """Trusted ``rules_key`` values for :class:`~timesio.domain.match.MatchRules`.

    Unknown keys fall back to :class:`~timesio.domain.match.StubMatchRules`.
    """

    STUB = "stub"
    FIND_FOUR = "find_four"
    MANCALA = "mancala"
    CARD_JITSU = "card_jitsu"
    CARD_JITSU_FIRE = "card_jitsu_fire"
    CARD_JITSU_WATER = "card_jitsu_water"
    SLED = "sled"
    TREASURE_HUNT = "treasure_hunt"


class SoloGameRulesKey(StrEnum):
    """Trusted ``rules_key`` values for solo arcade title engines.

    Bound on :class:`~timesio.domain.game_session.MiniGameDefinition`; titles
    without a key keep the shared stub score path.
    """

    BEAN_COUNTERS = "bean_counters"
    PUFFLE_ROUNDUP = "puffle_roundup"
    HYDRO_HOPPER = "hydro_hopper"
    ICE_FISHING = "ice_fishing"
    CART_SURFER = "cart_surfer"
    JET_PACK = "jet_pack"
    THIN_ICE = "thin_ice"
    PIZZATRON = "pizzatron"
    CATCHIN_WAVES = "catchin_waves"
    AQUA_GRABBER = "aqua_grabber"
    PAINT_BY_LETTERS = "paint_by_letters"


class BeanCountersMode(StrEnum):
    """Bean Counters / Jellybean Counters difficulty modes (wiki)."""

    NORMAL = "normal"
    JELLYBEAN_HARD = "jellybean_hard"
    JELLYBEAN_EXPERT = "jellybean_expert"
    JELLYBEAN_EXTREME = "jellybean_extreme"


class BeanCountersStampKind(StrEnum):
    """Remake / private-server Bean Counters stamp kinds (wiki descriptions).

    Classic Disney Club Penguin awarded **no** Bean Counters stamps
    (``Stamps awarded: No``). These kinds document remake criteria so a catalog
    can bind ``stamp_ids`` later; they are not Disney stamp-id claims.
    """

    COFFEE_MAKER = "coffee_maker"  # Beat normal mode
    PERFECT_EMPLOYEE = "perfect_employee"  # Beat with five lives
    FLOOR_IS_JAVA = "floor_is_java"  # Beat a level without dropping a bag
    JELLYBEANS = "jellybeans"  # Find Jellybean Counters
    JELLYBEAN_ENTHUSIAST = "jellybean_enthusiast"  # Beat hard Jellybean
    JELLYBEAN_PROFESSIONAL = "jellybean_professional"  # Beat expert Jellybean
    TERTIARY_JELLYBEAN = "tertiary_jellybean"  # Beat extreme Jellybean


class PuffleRoundupColor(StrEnum):
    """Classic Puffle Round-Up herd colors (wiki speed / sensitivity table)."""

    BLUE = "blue"
    PINK = "pink"
    GREEN = "green"
    BLACK = "black"
    PURPLE = "purple"
    RED = "red"
    YELLOW = "yellow"
    WHITE = "white"
    ORANGE = "orange"
    BROWN = "brown"


class PuffleRoundupStampKind(StrEnum):
    """Remake / private-server Puffle Round-Up stamp kinds (wiki descriptions).

    Classic Disney Club Penguin awarded **no** Round-Up stamps
    (``Stamps awarded: No`` / ``stamp_group_id`` 0). These kinds document remake
    criteria so a catalog can bind ``stamp_ids`` later; they are not Disney
    stamp-id claims.
    """

    BACK_TO_THE_WILD = "back_to_the_wild"  # Fail three roundups in a row
    FULL_ROUNDUP = "full_roundup"  # Complete a full roundup
    NICK_OF_TIME = "nick_of_time"  # Full roundup with <5 seconds left
    ULTIMATE_HERDER = "ultimate_herder"  # 145+ coins in one roundup
    COIN_COLLECTOR = "coin_collector"  # 2500 coins in one session
    MONOCHROME = "monochrome"  # 120+ coins from one color in a round
    GOLD_RUSH = "gold_rush"  # Capture 3 gold puffles in one roundup
    PRO_HERDER = "pro_herder"  # 500 coins in one playthrough


class HydroHopperCraft(StrEnum):
    """Hydro-Hopper ride craft (wiki Dock upgrades)."""

    INNER_TUBE = "inner_tube"
    WAKEBOARD = "wakeboard"


class HydroHopperStampKind(StrEnum):
    """Remake / private-server Hydro-Hopper stamp kinds (wiki descriptions).

    Classic Disney Club Penguin awarded **no** Hydro-Hopper stamps
    (``Stamps awarded: No``). These kinds document remake criteria so a catalog
    can bind ``stamp_ids`` later; they are not Disney stamp-id claims.
    """

    NAUTICAL_NOVICE = "nautical_novice"  # Reach level 5
    SAFE_TRAVELS = "safe_travels"  # Obtain an extra life ring
    EASY_GLIDING = "easy_gliding"  # Gain 1000 points in a game
    HYDRO_HURDLER = "hydro_hurdler"  # Jump over 3 obstacles in 1 jump
    SKILLED_AT_SEA = "skilled_at_sea"  # Reach level 10
    BALANCING_ACT = "balancing_act"  # Reach level 5 without losing a ring
    BUOY_BOUNCER = "buoy_bouncer"  # Jump over 5 obstacles in 1 jump
    CLOSE_CALL = "close_call"  # Get down to 0 rings, and back up to 3
    CRUISING_CHAMP = "cruising_champ"  # Earn 5000 points in 1 game
    SMOOTH_SAILING = "smooth_sailing"  # Reach level 5 without a single jump
    GRAND_GLIDER = "grand_glider"  # Reach level 10 without losing a ring
    MASTER_NAVIGATOR = "master_navigator"  # Reach level 16


class IceFishingCatch(StrEnum):
    """Ice Fishing catch kinds (wiki coin table)."""

    YELLOW_FISH = "yellow_fish"
    GRAY_FISH = "gray_fish"
    MULLET = "mullet"


class IceFishingHazard(StrEnum):
    """Ice Fishing hazards / knock-offs (wiki unlock by fish caught)."""

    JELLYFISH = "jellyfish"  # from 5 fish — shocks, loses worm
    SHARK = "shark"  # from 19 fish — bites worm / hooked fish
    CRAB = "crab"  # from 37 fish — cuts line, loses worm
    BARREL = "barrel"  # knocks fish off hook
    BOOT = "boot"  # knocks fish off hook


class IceFishingStampKind(StrEnum):
    """Classic Disney Ice Fishing stamp kinds (wiki + CP stamp group 52).

    Unlike Bean Counters / Hydro-Hopper / Puffle Round-Up (``stamp_group_id`` 0),
    Ice Fishing shipped a Disney stamp group. Kind → id mapping uses public CP
    stamp crumbs (372–390); clients still earn via existing ``st#sse``.
    """

    SNACK_ATTACK = "snack_attack"  # Feed a fish to a shark
    SHOCK_KING = "shock_king"  # 3 jellyfish shocks and finish
    FISHTASTIC = "fishtastic"  # Catch 15 fish without mistakes
    WORM_WIN = "worm_win"  # Finish without losing a worm
    CRAB_CUTS = "crab_cuts"  # 3 crab cuts and finish
    AFISHIONADO = "afishionado"  # Catch 45 fish without mistakes
    GRAY_GOODIES = "gray_goodies"  # Catch 15 gray fish
    FLY_FISHER = "fly_fisher"  # Catch 63 fish in under 5 minutes
    PRIZE_MULLET = "prize_mullet"  # Capture Mullet
    ACE_ANGLER = "ace_angler"  # 15 gray + Mullet, no worm lost


class CartSurferTrick(StrEnum):
    """Cart Surfer trick kinds (wiki + Timeline Mine cart stunts).

    Left/right variants are distinct for Trick Master (14 non-Jump tricks).
    """

    JUMP = "jump"  # 0 points; not counted for Trick Master
    SURF_JUMP = "surf_jump"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"
    SURF_TURN_LEFT = "surf_turn_left"  # duration-scaled
    SURF_TURN_RIGHT = "surf_turn_right"
    CART_GRIND_LEFT = "cart_grind_left"  # duration-scaled; no repeat-halving
    CART_GRIND_RIGHT = "cart_grind_right"
    SPIN_LEFT = "spin_left"
    SPIN_RIGHT = "spin_right"
    LEAP = "leap"
    CART_SLAM = "cart_slam"
    FLIP = "flip"
    HANDSTAND = "handstand"
    RUN_ON_TRACKS = "run_on_tracks"


class CartSurferStampKind(StrEnum):
    """Classic Disney Cart Surfer stamp kinds (wiki + Timeline group 28).

    Timeline ``games.json`` binds Cart Surfer ``stamp_group_id`` **28**; crumb
    stamp ids 206–228. Times.io maps these kinds onto that group for settle
    doubling / ``zo`` fields.
    """

    GREAT_BALANCE = "great_balance"  # Recover from a wobble (212)
    CART_PRO = "cart_pro"  # Earn 150 coins in one game (206)
    MINE_MARVEL = "mine_marvel"  # Perform 10 tricks in the cart (214)
    MINE_MISSION = "mine_mission"  # Perform 10 tricks out of the cart (216)
    TRICK_MASTER = "trick_master"  # Perform 14 different tricks (218)
    PUFFLE_POWER = "puffle_power"  # Recover from a wobble with a puffle (228)
    CART_EXPERT = "cart_expert"  # Earn 250 coins in one game (208)
    MINE_GRIND = "mine_grind"  # Grind around 8 corners (220)
    SURFS_UP = "surfs_up"  # Surf around 8 corners (222)
    FLIP_MANIA = "flip_mania"  # Flip 20 times in a row without crashing (224)
    ULTIMATE_DUO = "ultimate_duo"  # Perform 20 tricks with your puffle (226)
    CART_MASTER = "cart_master"  # Earn 350 coins in one game (210)


class JetPackCollectable(StrEnum):
    """Jet Pack Adventure collectable kinds (wiki)."""

    COIN_1 = "coin_1"
    COIN_10 = "coin_10"
    FUEL = "fuel"
    ONE_UP = "one_up"


class JetPackStampKind(StrEnum):
    """Classic Disney Jet Pack Adventure stamp kinds (wiki + Timeline group 11).

    Timeline ``games.json`` binds Jet Pack ``stamp_group_id`` **11**; crumb stamp
    ids 37–50 and 202–205. Times.io maps these kinds onto that group for settle
    doubling / ``zo`` fields.
    """

    LIFT_OFF = "lift_off"  # Take off and return to the launch pad (37)
    FUEL_RANK_1 = "fuel_rank_1"  # All fuel cans in level 1 (38)
    JET_PACK_5 = "jet_pack_5"  # Complete 5 levels (39)
    CRASH = "crash"  # Crash land at the Forest (40)
    FUEL_RANK_2 = "fuel_rank_2"  # All fuel cans in level 2 (41)
    FUEL_RANK_3 = "fuel_rank_3"  # All fuel cans in level 3 (42)
    FUEL_RANK_4 = "fuel_rank_4"  # All fuel cans in level 4 (43)
    FUEL_RANK_5 = "fuel_rank_5"  # All fuel cans in level 5 (44)
    ONE_UP_LEADER = "one_up_leader"  # Collect 2 x 1-ups (45)
    KERCHING = "kerching"  # Collect 650 coins (46)
    FUEL_COMMAND = "fuel_command"  # All fuel cans in 1 game (47)
    FUEL_WINGS = "fuel_wings"  # Fuel can while falling (48)
    ONE_UP_CAPTAIN = "one_up_captain"  # All 1-ups in one game (49)
    ACE_PILOT = "ace_pilot"  # Complete without collecting coins (50)
    PUFFLE_PILOT = "puffle_pilot"  # Bring a green puffle (202)
    PUFFLE_BONUS = "puffle_bonus"  # Green puffle collects 200 coins (203)
    PUFFLE_PLUS = "puffle_plus"  # Green puffle collects 450 coins (204)
    PUFFLE_BOOST = "puffle_boost"  # Puffle gas can at empty fuel (205)


class ThinIceStampKind(StrEnum):
    """Classic Disney Thin Ice stamp kinds (wiki + Timeline group 16).

    Timeline ``games.json`` binds Thin Ice ``stamp_group_id`` **16**; crumb
    stamp ids 63–71. Times.io maps these kinds onto that group for settle
    doubling / ``zo`` fields.
    """

    ONE_COIN_BAG = "one_coin_bag"  # Collect 1 coin bag (63)
    THREE_COIN_BAGS = "three_coin_bags"  # Collect 3 coin bags (64)
    SIX_COIN_BAGS = "six_coin_bags"  # Collect 6 coin bags (65)
    ICED_TREASURE = "iced_treasure"  # Find the hidden treasure room (66)
    TEN_COIN_BAGS = "ten_coin_bags"  # Collect 10 coin bags (67)
    ICE_BONUS = "ice_bonus"  # Completely melt 480 ice tiles (68)
    ICE_TREKKER = "ice_trekker"  # Push all blocks to the correct position (69)
    ALL_COIN_BAGS = "all_coin_bags"  # Collect all coin bags on every level (70)
    ICE_MASTER = "ice_master"  # Master all the mazes (71)


class PizzatronMode(StrEnum):
    """Pizzatron 3000 / Candytron 3000 play modes (wiki)."""

    NORMAL = "normal"
    CANDY = "candy"


class PizzatronOrderKind(StrEnum):
    """Wiki specialty orders used by stamp criteria."""

    HOT_SAUCE_SHRIMP = "hot_sauce_shrimp"  # Spice Sea
    HOT_SAUCE_SQUID = "hot_sauce_squid"  # Fiery Squids
    CHOCOLATE_JELLYBEAN = "chocolate_jellybean"  # Cocoa Beans (candy)
    PINK_SAUCE_MARSHMALLOW = "pink_sauce_marshmallow"  # Candy Land (candy)
    OTHER = "other"


class PizzatronStampKind(StrEnum):
    """Classic Disney Pizzatron 3000 stamp kinds (wiki + Timeline group 54).

    Timeline ``games.json`` binds Pizzatron ``stamp_group_id`` **54**; crumb
    stamp ids 392–410 (even). Times.io maps these kinds onto that group for
    settle doubling / ``zo`` fields.
    """

    FOOD_FIASCO = "food_fiasco"  # 3 wrong pizzas (392)
    JUST_DESSERT = "just_dessert"  # Play in Candy Mode (394)
    CHEFS_HAT = "chefs_hat"  # 20 pizzas without mistakes (396)
    SPICE_SEA = "spice_sea"  # 3 hot sauce + shrimp (398)
    COCOA_BEANS = "cocoa_beans"  # 3 jellybean + chocolate (400)
    FIERY_SQUIDS = "fiery_squids"  # 3 hot sauce + squid (402)
    CANDY_LAND = "candy_land"  # 3 pink sauce + marshmallow (404)
    PIZZA_CHEF = "pizza_chef"  # 30 pizzas without mistakes (406)
    PIZZA_MASTER = "pizza_master"  # 40 pizzas without mistakes (408)
    DESSERT_CHEF = "dessert_chef"  # 40 candy pizzas without mistakes (410)

class CatchinWavesMode(StrEnum):
    """Catchin' Waves game modes (wiki)."""

    SURF_LESSON = "surf_lesson"
    FREESTYLE = "freestyle"
    COMPETITION = "competition"
    SURVIVAL = "survival"


class CatchinWavesTrick(StrEnum):
    """Named Catchin' Waves tricks (wiki / Help Force fifteen-trick set)."""

    AERIAL_UP = "aerial_up"  # single-key 10 pts
    AERIAL_DOWN = "aerial_down"
    AERIAL_LEFT = "aerial_left"
    AERIAL_RIGHT = "aerial_right"
    ICEBREAKER = "icebreaker"  # two-key 20 pts
    COASTAL_KICK = "coastal_kick"
    BLENDER = "blender"
    LAZY_WAVE = "lazy_wave"
    BACKSTAND = "backstand"
    SURF_FEVER = "surf_fever"
    FRONTFLIP = "frontflip"  # duration-scaled
    BACKFLIP = "backflip"
    GRIND = "grind"  # duration-scaled combo
    TUBE = "tube"  # shooting the tube; duration-scaled
    SPIN = "spin"  # aerial spin jump; duration / spin count


class CatchinWavesStampKind(StrEnum):
    """Classic Disney Catchin' Waves stamp kinds (wiki + Timeline group 15).

    Timeline ``games.json`` binds Catchin' Waves ``stamp_group_id`` **15**;
    crumb stamp ids 93–114. Times.io maps these kinds onto that group for
    settle doubling / ``zo`` fields.
    """

    FIRST_TRICK = "first_trick"  # Master first trick (93)
    PUFFLE_SURFIN = "puffle_surfin"  # Red puffle surf lesson (94)
    EASY_FLIP = "easy_flip"  # Perform 1 flip (95)
    EASY_TUBE = "easy_tube"  # 100 point tube combo (96)
    EASY_GRIND = "easy_grind"  # 100 point grind combo (97)
    GRADUATE = "graduate"  # Finish surf lesson (98)
    TRICK_STAR = "trick_star"  # 13 different tricks (99)
    PODIUM_PUFFLE = "podium_puffle"  # 1st–3rd with puffle (100)
    FLIP_STAR = "flip_star"  # Jump and flip 3 times (101)
    EASY_JUMP = "easy_jump"  # Jump height of 8 penguins (102)
    SUPER_TUBE = "super_tube"  # 1000 point tube combo (103)
    EASY_SPIN = "easy_spin"  # 3 spin jump (104)
    SUPER_SPIN = "super_spin"  # 7 spin jump (105)
    SUPER_GRIND = "super_grind"  # 700 point grind combo (106)
    MAX_GRIND = "max_grind"  # 1200 point grind combo (107)
    FIRST_PLACE = "first_place"  # Win competition (108)
    MAX_FLIPS = "max_flips"  # Flip 10 times (109)
    HIGH_JUMP = "high_jump"  # Jump height of 20 penguins (110)
    MAX_TUBE = "max_tube"  # 5000 point tube combo (111)
    MAX_SPIN = "max_spin"  # 10 spin jump (112)
    SHARK = "shark"  # Spot the shark (113)
    SURVIVOR = "survivor"  # Complete Survival Mode (114)


class AquaGrabberArea(StrEnum):
    """Aqua Grabber dive areas (wiki)."""

    CLAM_WATERS = "clam_waters"
    SODA_SEAS = "soda_seas"


class AquaGrabberMission(StrEnum):
    """Aqua Grabber mission modes unlocked in order (wiki)."""

    MAIN_TREASURE = "main_treasure"
    RARE_TREASURE = "rare_treasure"
    NO_LIFE_LOSS = "no_life_loss"
    TIME_TRIAL = "time_trial"
    COMPRESSED_AIR = "compressed_air"


class AquaGrabberTreasure(StrEnum):
    """Collectible Aqua Grabber treasures (wiki coin table)."""

    PEARL_SHAPED_ROCK = "pearl_shaped_rock"  # 1 coin (clears without objectives)
    WHITE_PEARL = "white_pearl"  # 25
    BLACK_PEARL = "black_pearl"  # 50 (Clam rare)
    GRAND_PEARL = "grand_pearl"  # 300 (Clam main)
    CREAM_SODA_BARREL = "cream_soda_barrel"  # 50
    AMETHYST = "amethyst"  # 600 (Soda main)
    EMERALD = "emerald"  # 500 (Soda rare; crab path)
    CRAB_GOLD = "crab_gold"  # 20 each, up to 10 grabs
    WORM = "worm"  # stamp bait; wiki lists no coin value
    FLUFFY = "fluffy"  # 200
    MULLET = "mullet"  # 1000


class AquaGrabberStampKind(StrEnum):
    """Classic Disney Aqua Grabber stamp kinds (wiki + Timeline group 13).

    Timeline ``games.json`` binds Aqua Grabber ``stamp_group_id`` **13**; crumb
    stamp ids 72–89 and 91–92 (20 stamps). Times.io maps these kinds onto that
    group for settle doubling / ``zo`` fields.
    """

    SQUID_SPOTTER = "squid_spotter"  # 72
    AQUA_PUFFLE = "aqua_puffle"  # 73
    SODA_SUCCESS = "soda_success"  # 74
    CLAM_SUCCESS = "clam_success"  # 75
    SODA_MASTER = "soda_master"  # 76
    CLAM_MASTER = "clam_master"  # 77
    GET_FLUFFY = "get_fluffy"  # 78
    GET_THE_WORM = "get_the_worm"  # 79
    BUBBLE_CATCH = "bubble_catch"  # 80
    PEARL_CAPTURE = "pearl_capture"  # 81
    CLAM_TREASURE = "clam_treasure"  # 82
    SODA_TREASURE = "soda_treasure"  # 83
    CLAM_COMPRESS = "clam_compress"  # 84
    SODA_COMPRESS = "soda_compress"  # 85
    CLAM_PRESSURE = "clam_pressure"  # 86
    SODA_PRESSURE = "soda_pressure"  # 87
    CLAM_TIMER = "clam_timer"  # 88
    SODA_TIMER = "soda_timer"  # 89
    CRABS_TREASURE = "crabs_treasure"  # 91
    MULLET_CAPTURE = "mullet_capture"  # 92

class PaintByLettersBook(StrEnum):
    """Paint By Letters book rooms (wiki + Timeline games.json book1–3)."""

    MY_PUFFLE = "my_puffle"  # room 917
    BURNT_OUT_BULBS = "burnt_out_bulbs"  # room 918
    LIME_GREEN_DOJO_CLEAN = "lime_green_dojo_clean"  # room 919


class FindFourCell(IntEnum):
    """Board cell occupancy for Find Four (Connect Four)."""

    EMPTY = 0
    PLAYER_ONE = 1
    PLAYER_TWO = 2


class FindFourOutcome(StrEnum):
    """Terminal / in-progress outcome of a Find Four match."""

    ONGOING = "ongoing"
    WIN = "win"
    DRAW = "draw"


class MancalaOutcome(StrEnum):
    """Terminal / in-progress outcome of a Mancala match."""

    ONGOING = "ongoing"
    WIN = "win"
    DRAW = "draw"


class MancalaMoveFlag(StrEnum):
    """Authoritative Mancala sow result flags (Houdini ``zm`` third arg shape)."""

    NONE = "none"
    CAPTURE = "c"
    FREE_TURN = "f"


class CardJitsuElement(StrEnum):
    """Card-Jitsu elemental RPS tokens (fire / water / snow)."""

    FIRE = "f"
    WATER = "w"
    SNOW = "s"


class CardJitsuColor(StrEnum):
    """Card glow / color bank tokens used by match win sets."""

    RED = "r"
    BLUE = "b"
    GREEN = "g"
    YELLOW = "y"
    ORANGE = "o"
    PURPLE = "p"


class CardJitsuOutcome(StrEnum):
    """Terminal / in-progress outcome of a Card-Jitsu mat match."""

    ONGOING = "ongoing"
    WIN = "win"
    DRAW = "draw"


class CardJitsuWinPattern(StrEnum):
    """How a seat completed a Card-Jitsu color bank."""

    SAME_ELEMENT = "same_element"
    MIXED_ELEMENTS = "mixed_elements"


class CardJitsuMoveKind(StrEnum):
    """Authoritative move kinds for Card-Jitsu ``z#zm`` tokens."""

    DEAL = "deal"
    PICK = "pick"
    JUDGE = "judge"
    POWER = "power"


class CardJitsuWaterCellType(IntEnum):
    """Water board cell element types (client wire ints)."""

    FIRE = 0
    WATER = 1
    SNOW = 2
    EMPTY = 3


class CardJitsuWaterPhase(StrEnum):
    """Card-Jitsu Water match phase."""

    COUNTDOWN = "countdown"
    PLAYING = "playing"
    FINISHED = "finished"


class CardJitsuWaterMoveKind(StrEnum):
    """Inbound Water ``z#zm`` request codes (Timeline numeric tokens)."""

    READY = "103"
    SELECT_CARD = "110"
    MOVE = "120"
    THROW = "121"
    CYCLE_ROW = "cycle_row"
    CYCLE_CARD = "cycle_card"


class CardJitsuWaterCommand(StrEnum):
    """Outbound Water ``zm`` command tokens (``&``-joined body)."""

    BOARD_INIT = "bi"
    BOARD_VELOCITY = "bv"
    CARD_VELOCITY = "cv"
    CARD_INIT = "ci"
    PLAYER_INIT = "pi"
    PLAYER_INDEX = "po"
    COUNTDOWN_TICK = "tt"
    BOARD_NEW_ROW = "br"
    CARD_ADD = "ca"
    CARD_PICK = "cp"
    PLAYER_FAIL = "pf"
    PLAYER_THROW = "pt"
    PLAYER_MOVE = "pm"
    GAME_WON = "gw"
    PLAYER_DROWNED = "pd"
    PLAYER_KILL = "pk"
    GAME_ERROR = "ge"


class CardJitsuWaterOutcome(StrEnum):
    """Terminal / in-progress outcome of a Card-Jitsu Water match."""

    ONGOING = "ongoing"
    FINISHED = "finished"


class CardJitsuPowerId(IntEnum):
    """Classic Card-Jitsu power-card effect ids (client / wiki contract).

    Timing: ``on_played`` effects resolve when the card is thrown;
    ``on_scored`` effects resolve only if that seat wins the round.
    Current-round effects apply before judge; next-round effects arm
    ``powers`` for the following hand (Houdini ``CardJitsuLogic`` secondary).
    """

    REVERSE_VALUES = 1
    OWN_PLUS_TWO = 2
    OPPONENT_MINUS_TWO = 3
    DISCARD_SNOW = 4
    DISCARD_WATER = 5
    DISCARD_FIRE = 6
    DISCARD_RED = 7
    DISCARD_BLUE = 8
    DISCARD_GREEN = 9
    DISCARD_YELLOW = 10
    DISCARD_ORANGE = 11
    DISCARD_PURPLE = 12
    BLOCK_SNOW = 13
    BLOCK_FIRE = 14
    BLOCK_WATER = 15
    WATER_TO_FIRE = 16
    SNOW_TO_WATER = 17
    FIRE_TO_SNOW = 18


class CardJitsuFireMoveKind(StrEnum):
    """Inbound Card-Jitsu Fire board ``z#zm`` subtokens (wiki / Timeline wire)."""

    SPINNER = "is"
    CHOOSE_BOARD = "cb"
    CHOOSE_TRUMP = "ct"
    CHOOSE_OPPONENT = "co"
    CHOOSE_CARD = "cc"
    READY = "ir"


class CardJitsuFirePhase(StrEnum):
    """Authoritative Fire board turn phases."""

    SPIN = "spin"
    LAND = "land"
    CHOOSE_TRUMP = "choose_trump"
    CHOOSE_OPPONENT = "choose_opponent"
    BATTLE = "battle"
    READY = "ready"
    FINISHED = "finished"


class CardJitsuFireTileSymbol(StrEnum):
    """Outer-ring Fire board tile symbols (16-space layout)."""

    BATTLE = "b"
    SNOW = "s"
    WATER = "w"
    FIRE = "f"
    CYCLE = "c"


class CardJitsuFireBattleType(StrEnum):
    """Fire battle kinds: element/trump (``bt``) vs classic duel (``be``)."""

    TRUMP = "bt"
    DUEL = "be"


class CardJitsuFireOutcome(StrEnum):
    """Terminal / in-progress outcome of a Card-Jitsu Fire match."""

    ONGOING = "ongoing"
    WIN = "win"


class SledMoveKind(StrEnum):
    """Authoritative move kinds for Sled Racing ``z#zm`` stub tokens."""

    POS = "pos"
    FINISH = "finish"


class SledOutcome(StrEnum):
    """Terminal / in-progress outcome of a Sled Racing match stub."""

    ONGOING = "ongoing"
    FINISHED = "finished"


class TreasureHuntDirection(StrEnum):
    """Treasure Hunt dig axis (player 0 rows / player 1 columns)."""

    RIGHT = "right"
    DOWN = "down"


class TreasureHuntCell(IntEnum):
    """Treasure Hunt cell types (Houdini ``TreasureHuntLogic`` wire values)."""

    NONE = 0
    COIN = 1
    GEM = 2
    GEM_PIECE = 3
    EMERALD = 4


class TreasureHuntOutcome(StrEnum):
    """Terminal / in-progress outcome of a Treasure Hunt match stub."""

    ONGOING = "ongoing"
    FINISHED = "finished"


class MatchPhase(StrEnum):
    """Shared match lifecycle phases (lobby → settle → teardown)."""

    LOBBY = "lobby"
    READY = "ready"
    ACTIVE = "active"
    SETTLE = "settle"
    TEARDOWN = "teardown"


class MatchDisconnectPolicy(StrEnum):
    """What happens when a participant disconnects mid-match."""

    FORFEIT = "forfeit"
    ABANDON_SEAT = "abandon_seat"


class MatchFailureKind(StrEnum):
    """Why a match/waddle/table domain operation failed."""

    UNKNOWN_WADDLE = "unknown_waddle"
    UNKNOWN_TABLE = "unknown_table"
    WRONG_ROOM = "wrong_room"
    SEAT_FULL = "seat_full"
    ALREADY_SEATED = "already_seated"
    NOT_SEATED = "not_seated"
    BUSY = "busy"
    WRONG_PHASE = "wrong_phase"
    NOT_IN_MATCH = "not_in_match"
    INVALID_MOVE = "invalid_move"
    NOT_YOUR_TURN = "not_your_turn"
    SCORE_REJECTED = "score_rejected"


class MatchmakingTicketStatus(StrEnum):
    """Lifecycle of a deferred matchmaking-cluster ticket."""

    QUEUED = "queued"
    MATCHED = "matched"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class MatchmakingEventKind(StrEnum):
    """Events emitted by the in-memory matchmaking cluster stub."""

    TICKET_ENQUEUED = "ticket_enqueued"
    TICKET_CANCELLED = "ticket_cancelled"
    MATCH_FORMED = "match_formed"
    ASSIGNMENT_PUBLISHED = "assignment_published"


class MatchmakingBusTopic(StrEnum):
    """Thin pub/sub topics for matchmaking signals (not Kafka/NATS)."""

    TICKETS = "matchmaking.tickets"
    ASSIGNMENTS = "matchmaking.assignments"


class EventBusBackend(StrEnum):
    """Deferred bus backends — only ``MEMORY`` is implemented in stubs."""

    MEMORY = "memory"
    KAFKA = "kafka"
    NATS = "nats"


class EventBusTopic(StrEnum):
    """Well-known Kafka topic / NATS subject names (stubs; no live brokers)."""

    SYNC_INVALIDATE = "timesio.sync.invalidate"
    WORLD_FANOUT = "timesio.world.fanout"
    MATCHMAKING_TICKETS = "matchmaking.tickets"
    MATCHMAKING_ASSIGNMENTS = "matchmaking.assignments"


class ObjectStoreBackend(StrEnum):
    """Deferred object/blob backends — ``MEMORY`` / ``LOCAL_FS`` are stub-ready."""

    MEMORY = "memory"
    LOCAL_FS = "local_fs"
    S3 = "s3"


class PacketKind(StrEnum):
    XML = "xml"
    XT = "xt"
    POLICY = "policy"
    UNKNOWN = "unknown"


class ConnectionPhase(StrEnum):
    POLICY = "policy"
    LOGIN = "login"
    WORLD_PRE_JS = "world_pre_js"
    WORLD = "world"


class XtCategory(StrEnum):
    """XT category token (wire ``%xt%<category>%…%``)."""

    JOIN = "j"
    USER = "u"
    MESSAGE = "m"
    INVENTORY = "i"
    SETTING = "s"
    TABLE = "a"
    WADDLE = "z"
    WADDLE_GAME = "w"
    IGLOO = "g"
    PUFFLE = "p"
    BUDDY = "b"
    IGNORE = "n"
    NINJA = "ni"
    JUMP = "q"
    MAIL = "l"
    STAMP = "st"
    EPF = "f"
    TOY = "t"
    MODERATION = "o"
    REFRESH = "r"
    REDEEM = "red"
    PARTY = "party"
    TRANSFORM = "pt"
    MUSIC_TRACK = "musictrack"
    ERROR = "e"


class XtAction(StrEnum):
    """Base marker for category-scoped XT handler tokens."""


class JoinAction(XtAction):
    JOIN_SERVER = "js"
    JOIN_ROOM = "jr"
    JOIN_PLAYER = "jp"
    JOIN_GAME = "jg"
    GET_ROOM_SYNCED = "grs"
    GET_JOINED_IGLOO = "gji"


class UserAction(XtAction):
    """User-in-room category (`u#`) — presence + scripted speech / path actions.

    Clean-room: MIT Houdini ``XTPacket('u', …)`` contracts for movement, emote,
    snowball, safe chat, mascot message, joke / stage / tour lines, and follow-path
    (not Timeline GPL). AS2 and AS3 share these opcodes.
    """

    HEARTBEAT = "h"
    SEND_POSITION = "sp"
    SEND_FRAME = "sf"
    SEND_ACTION = "sa"
    SEND_EMOTE = "se"
    SEND_SAFE = "ss"
    SEND_SNOWBALL = "sb"
    SEND_MASCOT_MESSAGE = "sma"
    SEND_JOKE = "sj"
    SEND_STAGE_LINE = "sl"
    SEND_TOUR_GUIDE = "sg"
    FOLLOW_PATH = "followpath"


class MessageAction(XtAction):
    """Messages / chat category (`m#`)."""

    SEND_MESSAGE = "sm"


class WaddleAction(XtAction):
    """Waddle / multiplayer + solo arcade category (`z#`).

    Lobby seats + active match moves share this category with solo mini-game
    score / leave stubs (MIT Houdini ``zo``; leave-game ``lz`` from the
    project behavior inventory). Active-game entry ``jz`` also lands here for
    tables (Find Four / Mancala / Treasure Hunt / Card-Jitsu — seat join stays
    on ``a#jt``) and Sled arena readiness after waddle ``sw``. EPF mission
    entry stubs also land here: Spy Drills ``zr`` / ``zc`` and medal-stamp
    check ``epfsf``. Card-Jitsu mat entry stubs also land here: matchmaking
    ``jmm`` / ``lmm``, Sensei ``jsen``, igloo mat ``gwcj``
    (MIT Houdini ``XTPacket(..., ext='z')``). AS2 and AS3 share these opcodes.
    """

    JOIN_WADDLE = "jw"
    LEAVE_WADDLE = "lw"
    GET_WADDLE = "gw"
    GET_GAME = "gz"
    SEND_MOVE = "zm"
    JOIN_TABLE_GAME = "jz"
    GAME_OVER = "zo"
    LEAVE_GAME = "lz"
    GET_SPY_DRILLS = "zr"
    COMPLETE_SPY_DRILL = "zc"
    CHECK_EPF_MEDAL = "epfsf"
    JOIN_CARD_MATCHMAKING = "jmm"
    LEAVE_CARD_MATCHMAKING = "lmm"
    JOIN_SENSEI_MATCH = "jsen"
    GET_CARD_JITSU_MAT = "gwcj"


class WaddleGameAction(XtAction):
    """Match-entry category (`w#`) — join game from a waddle lobby / matchmaking.

    Clean-room: MIT Houdini ``XTPacket('w', 'jx')`` contract (not Timeline GPL).
    AS2 and AS3 share the same opcode. Seat join / leave / get stay on ``z#``
    (:class:`WaddleAction`); table seats use ``a#`` (:class:`TableAction`).
    """

    JOIN_GAME = "jx"


class TableAction(XtAction):
    """Table-seat category (`a#`) — join / leave / get room game tables.

    Clean-room: MIT Houdini ``XTPacket('a', 'jt'|'lt'|'gt')`` (not Timeline GPL).
    AS2 and AS3 share the opcodes. Active play uses ``z#jz`` / ``zm`` / ``gz``
    (see :class:`WaddleAction`); this surface is seat population only.
    """

    JOIN_TABLE = "jt"
    LEAVE_TABLE = "lt"
    GET_TABLES = "gt"


class ModerationToolAction(XtAction):
    """Moderator tools category (`o#`) — kick / mute."""

    KICK = "k"
    MUTE = "m"


class RefreshAction(XtAction):
    """Refresh / client sync category (`r#`)."""

    GET_COINS = "gtc"


class RedeemAction(XtAction):
    """Redemption-code category (`red#`) — join, redeem, catalog cart.

    Clean-room: MIT Houdini ``XTPacket(..., ext='red')`` contracts for
    ``rjs`` / ``rsc`` / ``rscrt`` (not Timeline GPL). Wire category is ``red``
    (distinct from refresh ``r#gtc``). AS2 covers standard codes; AS3 also
    covers CATALOG / treasure-book cart selection.
    """

    JOIN_REDEEM = "rjs"
    REDEEM_CODE = "rsc"
    REDEEM_CATALOG_CART = "rscrt"


class PuffleAction(XtAction):
    """Puffle category (`p#`) — AS2/AS3 walk, care, dig, backyard, care-station.

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``houdini/handlers/play/pet.py`` contracts (not Timeline GPL).
    """

    GET_PLAYER_PUFFLES = "pg"
    GET_MY_PUFFLES = "pgu"
    ADOPT = "pn"
    MOVE = "pm"
    WALK = "pw"
    PLAY = "pp"
    FRAME = "ps"
    REST = "pr"
    TREAT = "pt"
    FEED = "pf"
    BATH = "pb"
    INIT_INTERACTION_PLAY = "pip"
    INIT_INTERACTION_REST = "pir"
    INTERACTION_PLAY = "ip"
    INTERACTION_REST = "ir"
    INTERACTION_FEED = "if"
    GET_MY_PUFFLE_STATS = "pgmps"
    GET_PUFFLE_CARE_ITEMS = "pgpi"
    ADD_PUFFLE_CARE_ITEM = "papi"
    CARE_ITEM_DELIVERED = "pcid"
    CHECK_PUFFLE_NAME = "checkpufflename"
    CHECK_PUFFLE_NAME_SHORT = "pcn"
    GET_PUFFLE_HANDLER = "phg"
    SET_PUFFLE_HANDLER = "phs"
    PUFFLE_TRICK = "puffletrick"
    GET_DIG_COOLDOWN = "getdigcooldown"
    PUFFLE_DIG = "puffledig"
    PUFFLE_DIG_ON_COMMAND = "puffledigoncommand"
    REVEAL_GOLD_PUFFLE = "revealgoldpuffle"
    PUFFLE_SWAP = "puffleswap"
    PUFFLE_WALK_SWAP = "pufflewalkswap"
    RETURN_PUFFLE = "prp"
    UPDATE_PUFFLE_HAT = "puphi"
    CARE_STATION_MENU = "carestationmenu"
    CARE_STATION_MENU_CHOICE = "carestationmenuchoice"


class IglooAction(XtAction):
    """Igloo / furniture category (`g#`) — inventory, layout, details.

    Clean-room opcode contracts from the public Club Penguin Protocol wiki
    Standard Packets table and MIT Houdini handler signatures (not Timeline GPL).
    Place/move/remove share ``UPDATE_FURNITURE`` (full layout replace).
    AS3 ``GET_IGLOO_INVENTORY`` returns furniture + floors + igloos + locations.
    """

    GET_FURNITURE = "gf"
    GET_IGLOO_INVENTORY = "gii"
    ADD_FURNITURE = "af"
    ADD_FLOOR = "ag"
    ADD_IGLOO_TYPE = "au"
    ADD_LOCATION = "aloc"
    UPDATE_FURNITURE = "ur"
    GET_IGLOO_DETAILS = "gm"


class InventoryAction(XtAction):
    """Inventory / item category (`i#`) — list + buy clothing catalog items.

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``i#gi`` / ``i#ai`` contracts (not Timeline GPL).
    """

    GET_INVENTORY = "gi"
    ADD_ITEM = "ai"


class SettingAction(XtAction):
    """Setting / outfit category (`s#`) — equip or remove clothing slots.

    Clean-room: MIT Houdini ``s#upc``…``s#upp`` contracts. Unequip is ``item_id=0``
    (color cannot unequip). AS2 and AS3 share the same opcodes.
    """

    UPDATE_COLOR = "upc"
    UPDATE_HEAD = "uph"
    UPDATE_FACE = "upf"
    UPDATE_NECK = "upn"
    UPDATE_BODY = "upb"
    UPDATE_HAND = "upa"
    UPDATE_FEET = "upe"
    UPDATE_FLAG = "upl"
    UPDATE_PHOTO = "upp"


class MailAction(XtAction):
    """Mail / postcard category (`l#`) — start, list, send, read, delete.

    Clean-room: public Club Penguin Protocol wiki Mail Handlers + MIT Houdini
    ``l#mst`` / ``l#mg`` / ``l#ms`` / ``l#mc`` / ``l#md`` / ``l#mdp`` contracts
    (not Timeline GPL).
    """

    START_MAIL = "mst"
    GET_MAIL = "mg"
    SEND_MAIL = "ms"
    MAIL_CHECKED = "mc"
    DELETE_MAIL = "md"
    DELETE_MAIL_FROM_PLAYER = "mdp"


class MailSendStatus(IntEnum):
    """Outbound ``ms`` status token after a send attempt."""

    MAILBOX_FULL = 0
    OK = 1
    INSUFFICIENT_FUNDS = 2


class BuddyAction(XtAction):
    """Buddy / friends-list category (`b#`) — list, find, request, accept, remove.

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``b#gb`` / ``b#bf`` / ``b#br`` / ``b#ba`` / ``b#rb`` contracts (not Timeline GPL).
    This remains the **only** XT surface for friends; Friends-cp is a side-channel
    social plane (see ``domain/friends_cp.py`` + ``docs/friends-cp-firebase-stubs.md``).
    """

    GET_BUDDIES = "gb"
    BUDDY_FIND = "bf"
    BUDDY_REQUEST = "br"
    BUDDY_ACCEPT = "ba"
    BUDDY_REMOVE = "rb"


class IgnoreAction(XtAction):
    """Ignore / block-list category (`n#`) — list, add, remove.

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``n#gn`` / ``n#an`` / ``n#rn`` contracts (not Timeline GPL).
    Wire category ``n`` is ignore; Card-Jitsu uses ``ni#`` (:class:`XtCategory.NINJA`).
    """

    GET_IGNORE = "gn"
    ADD_IGNORE = "an"
    REMOVE_IGNORE = "rn"


class StampAction(XtAction):
    """Stamp book category (`st#`) — list, earn, recent sync, cover.

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``st#gps`` / ``st#sse`` / ``st#gmres`` / ``st#gsbcd`` / ``st#ssbcd``
    contracts (not Timeline GPL). Outbound earn notify uses single-form ``aabs``
    (not an inbound handler here). Wiki typo ``gbscd`` maps to wire ``gsbcd``.
    """

    GET_PLAYER_STAMPS = "gps"
    SEND_STAMP_EARNED = "sse"
    GET_RECENTLY_EARNED = "gmres"
    GET_STAMP_BOOK_COVER = "gsbcd"
    SET_STAMP_BOOK_COVER = "ssbcd"


class StampCoverPlacementKind(IntEnum):
    """Stamp-book cover placement discriminator on the XT wire.

    Clean-room: MIT Houdini ``st#gsbcd`` / ``st#ssbcd`` cover tokens
    (``type|id|x|y|rotation|depth``).
    """

    STAMP = 0
    FLAG = 1
    AWARD = 2


class EpfAction(XtAction):
    """EPF / PSA spy-phone category (`f#`) — agent, field ops, medals, COM.

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``f#epfga`` / ``epfsa`` / ``epfgr`` / ``epfgf`` / ``epfsf`` / ``epfai`` /
    ``epfgm`` / ``spy`` / ``epfgrantreward`` contracts (not Timeline GPL).
    Spy Drills + medal-stamp check use ``z#`` (:class:`WaddleAction`).
    """

    GET_AGENT_STATUS = "epfga"
    SET_AGENT_STATUS = "epfsa"
    GET_AGENT_POINTS = "epfgr"
    GET_FIELD_OP_STATUS = "epfgf"
    SET_FIELD_OP_STATUS = "epfsf"
    ADD_EPF_ITEM = "epfai"
    GET_COM_MESSAGES = "epfgm"
    SPY_PHONE = "spy"
    GRANT_REWARD = "epfgrantreward"


class ToyAction(XtAction):
    """Toy bag / open-book category (`t#`) — add (open) + remove (close).

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``t#at`` / ``t#rt`` contracts (not Timeline GPL). Owned bag rows track
    redemption / toy-bag inventory; open state is a hot room overlay.
    """

    ADD_TOY = "at"
    REMOVE_TOY = "rt"


class NinjaAction(XtAction):
    """Ninja / Card-Jitsu Sensei entry category (`ni#`) — ranks, levels, cards.

    Clean-room: public Club Penguin Protocol wiki Standard Packets + MIT Houdini
    ``ni#gnr`` / ``ni#gnl`` / ``ni#gcd`` / ``ni#gfl`` / ``ni#gwl`` / ``ni#gsl``
    contracts (not Timeline GPL). Wire category ``ni`` is ninja; ignore/block
    list owns ``n#`` (:class:`XtCategory.IGNORE`). Mat matchmaking / Sensei
    join / igloo mats use ``z#`` (:class:`WaddleAction`).
    """

    GET_NINJA_RANKS = "gnr"
    GET_NINJA_LEVEL = "gnl"
    GET_CARDS = "gcd"
    GET_FIRE_LEVEL = "gfl"
    GET_WATER_LEVEL = "gwl"
    GET_SNOW_LEVEL = "gsl"


class JumpAction(XtAction):
    """Server-jump category (`q#`) — mint Redis confirm for cross-world handoff.

    Clean-room: Club Penguin Protocol / private-server behavior inventory for
    ``q#sj`` (not Timeline GPL). Outbound confirm uses bare ``sj``; room peers
    see ``sjf``. Distinct from ``u#sj`` joke broadcast (:class:`UserAction`).
    """

    SERVER_JUMP = "sj"


class JumpLineMode(StrEnum):
    """Inbound ``q#sj`` mode token for JumpLine / friends cross-server clients."""

    JUMP_LINE = "jumpline"


class PartyAction(XtAction):
    """Party-event category (`party#`) — cookie state + quest progress.

    Clean-room: MIT Houdini ``XTPacket('party', …)`` contracts (not Timeline GPL).
    Party *rooms* still join via ``j#jr``; this surface is the event cookie / quest
    state clients load after entering a party. AS2 and AS3 share the opcodes.
    """

    GET_PARTY_COOKIE = "partycookie"
    MESSAGE_VIEWED = "msgviewed"
    COMMUNICATOR_MESSAGE_VIEWED = "qcmsgviewed"
    QUEST_TASK_COMPLETE = "qtaskcomplete"
    QUEST_TASK_UPDATE = "qtupdate"


class TransformAction(XtAction):
    """Player-avatar transformation category (`pt#`) — set sprite transform.

    Clean-room: MIT Houdini ``XTPacket('pt', 'spts')`` contract (not Timeline GPL).
    Outbound room broadcast uses single-form ``spts``. AS2 and AS3 share the opcode
    (Houdini gated Vanilla-only; Times.io serves both capabilities).
    """

    SET_PLAYER_TRANSFORMATION = "spts"


class MusicTrackAction(XtAction):
    """Sound Studio music-track category (`musictrack#`) — UGC tracks + likes.

    Clean-room: MIT Houdini ``XTPacket('musictrack', …)`` + ProtocolCP / Club Penguin
    Protocol wiki Music Track Handlers (not Timeline GPL). Wire category is the
    long-form ``musictrack`` token — **not** ``m#`` (chat). Houdini gated Vanilla;
    Times.io serves AS2 + AS3 with the same opcodes. Pattern text stays in Postgres;
    large patterns may mirror through ``ObjectStorePort`` (see domain/object_store).
    """

    BROADCASTING_MUSIC_TRACKS = "broadcastingmusictracks"
    GET_MY_MUSIC_TRACKS = "getmymusictracks"
    GET_SHARED_MUSIC_TRACKS = "getsharedmusictracks"
    LOAD_MUSIC_TRACK = "loadmusictrack"
    SAVE_MY_MUSIC_TRACK = "savemymusictrack"
    REFRESH_MY_TRACK_LIKES = "refreshmytracklikes"
    SHARE_MY_MUSIC_TRACK = "sharemymusictrack"
    DELETE_TRACK = "deletetrack"
    CAN_LIKE_TRACK = "canliketrack"
    LIKE_TRACK = "liketrack"


class FieldOpStatus(IntEnum):
    """Weekly field-op progress on the spy phone (0 idle → 1 active → 2 done)."""

    IDLE = 0
    ACTIVE = 1
    COMPLETE = 2


class SystemDefenderLevel(IntEnum):
    """System Defender campaign levels (Command Room overlay; not ``j#jg`` rooms).

    Clean-room: public Club Penguin Wiki System Defender level list (tutorial +
    six elite programs). Full tower-defense rules stay deferred.
    """

    TUTORIAL = 0
    ROGUE_BUGS = 1
    HERBERT = 2
    KLUTZY = 3
    TEST_BOTS = 4
    ULTIMATE_PROTOBOT = 5
    TRACK_HERBERT = 6


class EpfMedalCheckCode(StrEnum):
    """Outbound ``z#epfsf`` medal-stamp check codes (MIT Houdini ``epfsf``)."""

    NOT_AN_AGENT = "naa"
    NO_EARNED_MEDAL = "nem"
    ALREADY_HAS_MEDAL = "ahm"


class ClothingSlot(StrEnum):
    """Outfit slot on ``penguin_profiles`` / ``PlayerRuntime`` (maps to ``ItemKind``)."""

    COLOR = "color"
    HEAD = "head"
    FACE = "face"
    NECK = "neck"
    BODY = "body"
    HAND = "hand"
    FEET = "feet"
    FLAG = "flag"
    PHOTO = "photo"


class XmlAction(StrEnum):
    """SmartFox XML ``action`` attribute values used by gateways."""

    POLICY = "policy"
    VER_CHK = "verChk"
    RND_K = "rndK"
    LOGIN = "login"
    API_OK = "apiOK"
    API_KO = "apiKO"


class BanDurationKind(StrEnum):
    """How remaining ban time is presented on the wire (601 vs 602)."""

    HOURS = "hours"
    MINUTES = "minutes"


class BanReasonCode(StrEnum):
    """Durable ban reason codes stored on ``bans.reason_code``."""

    MANUAL = "manual"
    TOXICITY = "toxicity"
    EXPLOIT = "exploit"
    UNDERAGE_POLICY = "underage_policy"
    OTHER = "other"


class ModerationAction(StrEnum):
    """Moderator / system enforcement actions (not all are bans)."""

    WARN = "warn"
    MUTE = "mute"
    KICK = "kick"
    BAN = "ban"
    UNBAN = "unban"


class ChatFilterDecision(StrEnum):
    """Outcome of rules / LLM chat scoring for one message."""

    ALLOW = "allow"
    BLOCK = "block"
    MUTE = "mute"
    KICK = "kick"
    BAN = "ban"


class ModerationTimeoutPolicy(StrEnum):
    """What to do when the optional LLM moderation call times out."""

    FAIL_OPEN = "fail_open"
    FAIL_CLOSED = "fail_closed"


class ChatDropReason(StrEnum):
    """Why a chat message was not room-broadcast."""

    DISABLED = "disabled"
    NOT_IN_ROOM = "not_in_room"
    SENDER_MISMATCH = "sender_mismatch"
    EMPTY = "empty"
    MUTED = "muted"
    STEALTH = "stealth"
    MASCOT = "mascot"
    COMMAND = "command"
    RATE_LIMITED = "rate_limited"
    BLOCKED = "blocked"
    ENFORCEMENT = "enforcement"


class ChatCommandName(StrEnum):
    """Built-in ``!`` command names (registry keys; no magic strings)."""

    HELP = "help"
    ID = "id"
    PING = "ping"
    COINS = "coins"


class ChatCommandStatus(StrEnum):
    """Outcome of one chat-command dispatch."""

    OK = "ok"
    UNKNOWN = "unknown"
    DENIED = "denied"
    ERROR = "error"


class ExtensionKind(StrEnum):
    """Independent extension points for the trusted startup module registry."""

    CHAT_COMMAND = "chat_command"
    MATCH_RULES = "match_rules"
    MOD_TOOL = "mod_tool"


class ExtensionSource(StrEnum):
    """Where an extension may come from — only ``IN_TREE`` is supported."""

    IN_TREE = "in_tree"


class ModerationToolStatus(StrEnum):
    """Outcome of an ``o#k`` / ``o#m`` moderation-tool attempt."""

    OK = "ok"
    DENIED = "denied"
    TARGET_MISSING = "target_missing"
    INVALID_TARGET = "invalid_target"


class RedeemCodeType(StrEnum):
    """Redemption code kind vocabulary (``redemption_codes.type_code``)."""

    STANDARD = "STANDARD"
    CATALOG = "CATALOG"
    GOLDEN = "GOLDEN"
    CARD = "CARD"
    INNOCENT = "INNOCENT"


class CoinLedgerReason(StrEnum):
    """Append-only coin ledger reason vocabulary (no free-form magic strings)."""

    PURCHASE = "purchase"
    GAME_SETTLE = "game_settle"
    ADMIN_ADJUST = "admin_adjust"
    STARTER_GRANT = "starter_grant"
    REFUND = "refund"
    PUFFLE_CARE = "puffle_care"
    PUFFLE_CARE_ITEM = "puffle_care_item"
    PUFFLE_ADOPT = "puffle_adopt"
    PUFFLE_DIG = "puffle_dig"
    FURNITURE_BUY = "furniture_buy"
    FLOOR_BUY = "floor_buy"
    IGLOO_TYPE_BUY = "igloo_type_buy"
    LOCATION_BUY = "location_buy"
    POSTAL_STAMP = "postal_stamp"
    REDEMPTION = "redemption"
    PARTY_QUEST = "party_quest"
    OTHER = "other"


class PuffleCareKind(StrEnum):
    """Named care actions that mutate owned-puffle meters."""

    FEED = "feed"
    PLAY = "play"
    REST = "rest"
    TREAT = "treat"
    BATH = "bath"


class DigTreasureKind(StrEnum):
    """Puffle-dig treasure categories (wire type ids 0–4)."""

    COINS = "coins"
    FOOD = "food"
    FURNITURE = "furniture"
    CLOTHING = "clothing"
    GOLDEN = "golden"

    @property
    def wire_id(self) -> int:
        return {
            DigTreasureKind.COINS: 0,
            DigTreasureKind.FOOD: 1,
            DigTreasureKind.FURNITURE: 2,
            DigTreasureKind.CLOTHING: 3,
            DigTreasureKind.GOLDEN: 4,
        }[self]


class ItemKind(StrEnum):
    """Catalog kind for ``items.kind_code`` (clothing slots + awards)."""

    COLOR = "color"
    HEAD = "head"
    FACE = "face"
    NECK = "neck"
    BODY = "body"
    HAND = "hand"
    FEET = "feet"
    FLAG = "flag"
    PHOTO = "photo"
    AWARD = "award"
    OTHER = "other"


class StampDifficulty(StrEnum):
    """Stamp difficulty vocabulary for ``stamps.difficulty_code``."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    EXTREME = "extreme"


class FriendshipStatus(StrEnum):
    """Durable friend-edge state (online flags stay in Redis)."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    BLOCKED = "blocked"


class FriendsCpPresenceState(StrEnum):
    """Friends-cp side-channel presence card state (not Redis SoR)."""

    OFFLINE = "offline"
    ONLINE = "online"
    AWAY = "away"


class FriendsCpEventKind(StrEnum):
    """Events emitted by the in-memory Friends-cp plane stub."""

    PRESENCE_CHANGED = "presence_changed"
    BEST_FRIEND_CHANGED = "best_friend_changed"
    CHARACTER_BUDDY_ADDED = "character_buddy_added"


class FirebaseAuthStubStatus(StrEnum):
    """Outcome of the deferred ``$fire`` Firebase login stub."""

    DEFERRED = "deferred"
    REJECTED = "rejected"


class IglooPrivacy(StrEnum):
    """Who may enter an igloo home."""

    OPEN = "open"
    FRIENDS = "friends"
    PRIVATE = "private"


class ModerationNoteKind(StrEnum):
    """Staff note kinds on ``moderation_notes.kind_code`` (beside bans)."""

    GENERAL = "general"
    WARNING = "warning"
    WATCH = "watch"
    APPEAL = "appeal"
    OTHER = "other"


class AuthFailureKind(StrEnum):
    """Why credential login failed (always maps to wire ``LOGIN_FAIL``)."""

    INVALID_CREDENTIALS = "invalid_credentials"
    ARENA_DENIED = "arena_denied"
    PROFILE_MISSING = "profile_missing"
    CONFIRM_INVALID = "confirm_invalid"
    RATE_LIMITED = "rate_limited"


class LoginArena(StrEnum):
    """Allowed SmartFox login ``z`` arena values."""

    W1 = "w1"


class RateLimitSurface(StrEnum):
    """Which ingress path a rate-limit policy protects."""

    LOGIN = "login"
    CHAT = "chat"
    ADMIN = "admin"


class RateLimitAlgorithm(StrEnum):
    """Limiter algorithm (Redis + in-memory implementations share the same enum)."""

    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"


class RateLimitFailPolicy(StrEnum):
    """Behavior when the Redis (or backend) call itself fails.

    Distinct from :class:`ModerationTimeoutPolicy` (LLM timeout). Documented
    defaults: login/admin **fail-closed** (deny on infra error — brute-force /
    staff-surface protection); chat **fail-open** (allow on infra error —
    availability; spam is softer than credential stuffing).
    """

    FAIL_OPEN = "fail_open"
    FAIL_CLOSED = "fail_closed"


class RedisKeyPrefix(StrEnum):
    """Redis key families (presence / confirm / population / rate limits)."""

    CONFIRM = "conf"
    ONLINE = "online"
    USERS = "users"
    SERVER = "server"
    SERVERS = "servers"
    LOGIN_RATE = "rl:login"
    CHAT_RATE = "rl:chat"
    ADMIN_RATE = "rl:admin"
    PARTY_COOKIE = "partycookie"


class SyncChannel(StrEnum):
    """Invalidate / NOTIFY channel names for live catalog sync (no Refresh polling)."""

    CATALOG_ALL = "catalog"
    CATALOG_PLACES = "catalog.places"
    CATALOG_ITEMS = "catalog.items"
    CATALOG_FLOORS = "catalog.floors"
    CATALOG_FURNITURE = "catalog.furniture"
    CATALOG_IGLOO_TYPES = "catalog.igloo_types"
    CATALOG_LOCATIONS = "catalog.locations"
    CATALOG_PUFFLE_TYPES = "catalog.puffle_types"
    CATALOG_STAMPS = "catalog.stamps"
    COINS_CHANGED = "coins_changed"
    PLAYER_INVALIDATE = "player_invalidate"


def xt_action_key(category: XtCategory | str, action: XtAction | str) -> str:
    """Build dual-form action key ``j#jr`` from category + handler tokens."""
    cat = category.value if isinstance(category, XtCategory) else category
    act = action.value if isinstance(action, XtAction) else str(action)
    if "#" in act:
        return act
    return f"{cat}#{act}"
