# Card-Jitsu Water Sensei / Water mat entry stubs

**Status:** entry stubs beyond classic Sensei / Dojo color-bank / Fire Sensei  
**Constraint:** Apache-2.0 clean-room — Timeline + Club Penguin wiki primary; MIT Houdini secondary; no Timeline GPL copied.

## Surfaces

| Opcode | Room gate | Role |
|--------|-----------|------|
| `z#jsen` | Sensei `951` | Classic temporary Sensei mat → arena `998` + `scard` (`rules_key=card_jitsu`) |
| `z#jsen` | Fire Sensei `953` | Fire temporary Sensei mat → arena `997` + `scard` (`rules_key=card_jitsu_fire`) |
| `z#jsen` | Water Sensei `954` | Water temporary Sensei mat → arena `995` + `scard` (`rules_key=card_jitsu_water`) |
| `z#jsen` | other | Silent no-op (Timeline room gate) |
| Water mat fill | Dojo Water `816` waddles `410–413` | Arena transfer + `cjms` + shared `sw` start |

Outbound packets use expanded names (`StartCardMatchPacket`, `StartCardJitsuWaterMatchPacket`). No raw `%xt%` f-strings in domain.

## MatchRules

`CardJitsuWaterMatchRules` (`rules_key=card_jitsu_water`) — Water waterfall board (see [card-jitsu-water-board.md](./card-jitsu-water-board.md)):

- Inbound Timeline codes `103` / `110` / `120` / `121` on shared `z#zm`
- Outbound `&`-joined Water commands via `CardJitsuWaterGameMovePacket`
- Forfeit / gong / last-standing settle (÷10 → coins)

Registered via `BuiltinCardJitsuWaterMatchRulesModule` on the trusted `#47` `ModuleRegistry`.

## Id remaps + Dojo Water room note

Timeline Water mats `{300–303}` collide with Cove Treasure Hunt tables `300–307` and Fire mats already remapped to `400–403`. Water mats seed as MatchService waddles **`410–413`** (seat counts `2/2/3/4`) while keeping client room/arena ext ids `816` / `995` / Sensei `954`.

**Dojo Water ext_id:** Times.io uses **`816`**. Timeline crumbs (`room_key=dojowater`), Timeline Water handler (`getRoomByExtId(816)`), and Club Penguin wiki room id **816** agree. Adjacent Timeline id **`813`** is **Gold Mine** (`cavemine`), not Dojo Water — do not bind Water mats there.

## Out of scope

- Live velocity timers, Sensei AI, stamps / Water XP / `nr`, live crumb card SoR (see board doc)
- Snow Sensei / Snow mats
- Fire board engine (Fire **entry** stubs already landed; board is TI-88)
