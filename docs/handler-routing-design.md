# Handler routing design (locked intent)

**Status:** design locked 2026-12-07; implemented on core-basics branch.  
**No module auto-discovery.**

## Goals

- **Default:** FastAPI-like `@router.on(...)` **functions**.
- **Optional:** class-style / declarative handlers kept available for people who prefer that style, or when it *really* makes sense (shared state/helpers) — not required.
- Per-packet **Pydantic (or dataclass) body** types that decode XT args.
- Opcodes via typed enums: base `XtAction` / category-scoped enums (e.g. `JoinAction.JOIN_ROOM` → `jr` under `j#`). Router type-checks action vs router prefix.
- Category routers declare default **`phases=`** on the router; override per-handler only when needed.
- Category packages (`handlers/join/`, `user/`, `message/`, `waddle/`): `__init__.py` exports the router/public names and may hold **shared** category types/helpers; **per-opcode handlers** live in sibling modules (e.g. `join/server.py`, `join/room.py`).
- Always keep a **raw** escape hatch: plain string actions, no body model, `@router.on("j#jr")` / `register(...)`.
- Handlers may take **no body**, **body only**, and/or **`DecodedPacket` / raw args** alongside body (original `%`-split payload stays available).
- **No** module auto-discovery; manual `include_router`.

### Enum sketch

```python
class XtCategory(StrEnum):
    JOIN = "j"
    USER = "u"

class XtAction(StrEnum):
    """Base marker for typed actions."""

class JoinAction(XtAction):
    JOIN_SERVER = "js"
    JOIN_ROOM = "jr"
    JOIN_PLAYER = "jp"

join_router = PacketRouter(prefix=XtCategory.JOIN, phases=(...))
# join_router.on(JoinAction.JOIN_ROOM)  # typed; reject UserAction here
# join_router.on("j#jr")               # raw still OK
```

### Body + raw

```python
@join_router.on(JoinAction.JOIN_ROOM)
async def join_room(
    body: JoinRoomBody,
    packet: DecodedPacket,  # raw action/args/room_id/raw line still here
    session: Session,
) -> None: ...

@join_router.on(JoinAction.JOIN_ROOM)
async def join_room_no_body(packet: DecodedPacket, session: Session) -> None: ...
```

## XT categories (Club Penguin / Timeline)

Wire shape: `%xt%<category>%<handler>%<roomInternalId>%...%`  
Full action key today: `"j#jr"`, `"u#sp"`, …

| Prefix | Meaning | Examples |
|--------|---------|----------|
| **`j#`** | **Join** (server/room/igloo), not “all room gameplay” | `j#js`, `j#jr`, `j#jp`, `j#grs`, `j#gji` |
| **`u#`** | **User** actions (often while in a room) | `u#sp` move, `u#h` heartbeat, `u#se` emote, `u#sf`/`sa`/`ss`/`sb` |
| **`m#`** | Messages / chat | `m#sm` (``message_router`` / ``MessageAction.SEND_MESSAGE``) |
| **`i#`** | Inventory / items | |
| **`a#`** | Table games | `a#jt` / `lt` (deferred) |
| **`z#`** | Waddle / multiplayer games | `z#jw` / `lw` / `gw` / `gz` / `zm`; Card-Jitsu mat `jmm` / `lmm` / `jsen` / `gwcj` |
| **`w#`** | Waddle match entry | `w#jx` (join game) |
| **`g#`** | Igloo furniture/etc. | |
| **`p#`** | Puffles | |
| **`n#`** | Ignore / block list | `n#gn` / `an` / `rn` |
| **`ni#`** | Ninja / Card-Jitsu Sensei entry | `ni#gnr` / `gnl` / `gcd` / `gfl` / `gwl` / `gsl` |
| **`q#`** | Server jump / related | `q#sj` |
| **`e`** | Error (often bare `e`, not always `#`) | |

So a “Room based router” in the product sense usually means **`j#` (join)** + **`u#` (user-in-room)** together under a world gateway, not a single letter. Prefer category packages `protocol/handlers/join/` + `protocol/handlers/user/` (each with its own `PacketRouter`), not top-level `join.py` / `user.py`.

## Proposed API (sketch)

```python
# protocol/handlers/join/__init__.py — category bodies + public exports
class JoinRoomBody(BaseModel): ...
from .router import join_router
from .room import join_room  # registers on join_router; imports JoinRoomBody from package

# protocol/handlers/join/router.py
join_router = PacketRouter(prefix=XtCategory.JOIN, phases=(...))

# protocol/handlers/join/room.py — per-opcode handler only
@join_router.on(JoinAction.JOIN_ROOM)
async def join_room(body: JoinRoomBody, session: Session, engine: WorldEngine) -> None:
    ...

# protocol/handlers/__init__.py
world_router = PacketRouter()
world_router.include_router(join_router)   # manual mount
world_router.include_router(user_router)
world_router.register(..., raw_fn)         # raw full-action escape hatch always available
```

Manual `build_world_router()` (or equivalent) **explicitly** `include_router`s child routers — no scanning `handlers/` packages.

## Non-goals

- Auto-import / plugin discovery of handler modules.
- Forcing every handler into a class.
