# Card-Jitsu Snow entry stubs

**Status:** world-side entry handoff (not Fire/Water-shaped Sensei mats)  
**Constraint:** Apache-2.0 clean-room — Timeline + Club Penguin wiki primary; MIT Houdini / Snowflake secondary; no Timeline GPL copied.

## Why this is not a Sensei / mat pack

| Surface | Classic / Fire / Water | Snow |
|---------|------------------------|------|
| Sensei room | `951` / `953` / `954` | **none** (wiki Snow Dojo has no Sensei cushion) |
| Practice mats + `cjms` | Dojo / Fire / Water mats | **none** (wiki + Timeline) |
| Game room | arenas `998` / `997` / `995` | Snow game **`996`** |
| World entry XT | `jsen` / mat fill | Join **`996`** → outbound **`mpsk`** |

Timeline maps `MULTIPLAYER_GAMES[996]` to a Snow room that mints a multiplayer session key and emits `mpsk` for the external Card-Jitsu Snow client. Water Sensei (`954`) / Water mats remain the Fire-shaped sibling if mats/`jsen`/`cjms` are needed next.

## Surfaces

| Opcode / path | Room | Role |
|---------------|------|------|
| `j#jr` → place | Snow Dojo `326` | Host place (no special XT) |
| `j#jr` → place | Snow game `996` | Emit `MultiplayerSessionKeyPacket` (`mpsk`) |
| `z#jsen` | `996` / `326` | Still silent (room gate remains `951` / `953` only) |

Outbound packet uses the expanded name `MultiplayerSessionKeyPacket`. No raw `%xt%` f-strings in domain.

## Session key stub

`CardJitsuSnowService` mints an opaque token for `mpsk`. Live Timeline behavior stores a raw key in Redis (`mp_session:<swid>`) and wires `bcrypt(key)` — **deferred** here (no Snowflake / Redis binding in this stub).

## Out of scope

- Full Snow board / Tusk battle / power cards (Snowflake server)
- Invented Snow mats or a fake Snow Sensei `jsen` room
- bcrypt + Redis `mp_session` production handoff
- Water Sensei / Water mats (`954` / `816` / `995`)
