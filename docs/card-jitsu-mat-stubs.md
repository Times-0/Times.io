# Card-Jitsu mat MatchRules

**Status:** meaningful mat rules beyond entry stubs (color-bank win conditions)  
**Constraint:** Apache-2.0 clean-room — Timeline + Club Penguin wiki primary; MIT Houdini secondary; no Timeline GPL copied.

## Surfaces

| Opcode | Enum | Module | Role |
|--------|------|--------|------|
| `z#jmm` | `WaddleAction.JOIN_CARD_MATCHMAKING` | `handlers/ninja/matchmaking.py` | Enqueue; emit `jmm` / `tmm`; pair → `scard` |
| `z#lmm` | `WaddleAction.LEAVE_CARD_MATCHMAKING` | `handlers/ninja/matchmaking.py` | Leave queue (silent) |
| `z#jsen` | `WaddleAction.JOIN_SENSEI_MATCH` | `handlers/ninja/sensei_match.py` | Temporary Sensei mat + `scard` |
| `z#gwcj` | `WaddleAction.GET_CARD_JITSU_MAT` | `handlers/ninja/mat.py` | Ensure igloo mat waddle (ids clamped 200–300) |
| `z#zm` | `WaddleAction.SEND_MOVE` | `handlers/waddle/match.py` | Joins args into `pick\|f\|5\|b` / `deal` tokens for rules |

Outbound packets use expanded names (`JoinCardMatchmakingPacket`, `StartCardMatchPacket`, …). No raw `%xt%` f-strings in domain.

## MatchRules

`CardJitsuMatchRules` (`rules_key=card_jitsu`) — simultaneous pick → elemental RPS judge → **color-bank** win:

- Fire beats snow; snow beats water; water beats fire.
- Same element → higher value (2–12) wins; equal value → tie (no bank gain).
- Round winner banks their played card (`element` + `color` + `value`).
- Match win: three of one element with distinct colors, **or** one of each element with distinct colors.
- Both seats completing a bank on the same judge → draw.

Registered via `BuiltinCardJitsuMatchRulesModule` on the trusted `#47` `ModuleRegistry` (crash-isolated through `IsolatedMatchRules`).

## Dojo Court table→active match XT loop

Dojo mats `310–313` seed on **`TableService`** (room `320`) with `rules_key=card_jitsu`, mirroring Find Four / Mancala:

`a#jt` → `z#jz` / `uz` → `sz` `CardJitsu` → `z#zm` (`deal` / `pick|…`) / `gz` → leave / `zo`

Players stay in Dojo Court (no arena `sw`). Temporary Sensei / matchmaking / igloo mats (`z#jsen` / `jmm` / `gwcj`) remain on `MatchService` with arena `998`.

## Out of scope

- Full Card-Jitsu Fire / Water / Snow battle engines (Fire **entry** stubs: [card-jitsu-fire-sensei-stubs.md](./card-jitsu-fire-sensei-stubs.md); Water **entry** stubs: [card-jitsu-water-sensei-stubs.md](./card-jitsu-water-sensei-stubs.md); Snow **mpsk** entry: [card-jitsu-snow-entry-stubs.md](./card-jitsu-snow-entry-stubs.md))
- Power-card effects / live crumb hand deal catalogs
- Real stamp awards / belt XP thresholds beyond Sensei entry
- Card-Jitsu `jz` nick/color/belt form (table loop uses Find Four seat-only `jz`)
