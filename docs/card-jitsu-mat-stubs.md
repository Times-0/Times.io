# Card-Jitsu mat MatchRules

**Status:** classic mat rules — color-bank wins + deal/hand + power-card effects  
**Constraint:** Apache-2.0 clean-room — Timeline + Club Penguin wiki primary; MIT Houdini secondary; no Timeline GPL copied.

## Surfaces

| Opcode | Enum | Module | Role |
|--------|------|--------|------|
| `z#jmm` | `WaddleAction.JOIN_CARD_MATCHMAKING` | `handlers/ninja/matchmaking.py` | Enqueue; emit `jmm` / `tmm`; pair → `scard` |
| `z#lmm` | `WaddleAction.LEAVE_CARD_MATCHMAKING` | `handlers/ninja/matchmaking.py` | Leave queue (silent) |
| `z#jsen` | `WaddleAction.JOIN_SENSEI_MATCH` | `handlers/ninja/sensei_match.py` | Temporary Sensei mat + `scard` |
| `z#gwcj` | `WaddleAction.GET_CARD_JITSU_MAT` | `handlers/ninja/mat.py` | Ensure igloo mat waddle (ids clamped 200–300) |
| `z#zm` | `WaddleAction.SEND_MOVE` | `handlers/waddle/match.py` | `deal` / `pick` (+ `power`/`judge` follow-ups) |

Outbound packets use expanded names (`JoinCardMatchmakingPacket`, `StartCardMatchPacket`, `GameMovePacket`, …). No raw `%xt%` f-strings in domain.

## MatchRules

`CardJitsuMatchRules` (`rules_key=card_jitsu`):

- **Deal:** fill hand to five from in-match starter catalog; wire `instance|catalog|e|v|c|power`.
- **Pick:** hand instance id (legacy `pick|e|v|c` kept for synthetic tests).
- **Judge:** fire beats snow; snow beats water; water beats fire; same element → higher value (2–12); equal → tie.
- **Power cards:** ids 1–18 (reverse, ±2, discard element/color, element replace, block) — see [card-jitsu-deal-power.md](./card-jitsu-deal-power.md).
- **Banks:** round winner banks original catalog element/color/value; win = three same element distinct colors **or** one of each element distinct colors; dual completion → draw.

Registered via `BuiltinCardJitsuMatchRulesModule` on the trusted `#47` `ModuleRegistry` (crash-isolated through `IsolatedMatchRules`).

## Dojo Court table→active match XT loop

Dojo mats `310–313` seed on **`TableService`** (room `320`) with `rules_key=card_jitsu`, mirroring Find Four / Mancala:

`a#jt` → `z#jz` / `uz` → `sz` `CardJitsu` → `z#zm` (`deal` / `pick` / follow-ups) / `gz` → leave / `zo`

Players stay in Dojo Court (no arena `sw`). Temporary Sensei / matchmaking / igloo mats (`z#jsen` / `jmm` / `gwcj`) remain on `MatchService` with arena `998`.

## Out of scope

- Full Card-Jitsu Fire / Snow battle engines (Fire **entry** stubs: [card-jitsu-fire-sensei-stubs.md](./card-jitsu-fire-sensei-stubs.md); Snow **mpsk** entry: [card-jitsu-snow-entry-stubs.md](./card-jitsu-snow-entry-stubs.md)). Water **board** is separate: [card-jitsu-water-board.md](./card-jitsu-water-board.md) (entry: [card-jitsu-water-sensei-stubs.md](./card-jitsu-water-sensei-stubs.md)).
- Live Postgres / crumb card ownership SoR for deal (starter catalog only)
- Real stamp awards / belt XP thresholds beyond Sensei entry
- Card-Jitsu `jz` nick/color/belt form (table loop uses Find Four seat-only `jz`)
