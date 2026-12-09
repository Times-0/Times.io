# Card-Jitsu Fire Sensei / Fire mat entry stubs

**Status:** entry stubs beyond classic Sensei / Dojo color-bank; **board engine** in [card-jitsu-fire-board.md](./card-jitsu-fire-board.md)  
**Constraint:** Apache-2.0 clean-room — Timeline + Club Penguin wiki primary; MIT Houdini secondary; no Timeline GPL copied.

## Surfaces

| Opcode | Room gate | Role |
|--------|-----------|------|
| `z#jsen` | Sensei `951` | Classic temporary Sensei mat → arena `998` + `scard` (`rules_key=card_jitsu`) |
| `z#jsen` | Fire Sensei `953` | Fire temporary Sensei mat → arena `997` + `scard` (`rules_key=card_jitsu_fire`) |
| `z#jsen` | other | Silent no-op (Timeline room gate) |
| Fire mat fill | Dojo Fire `812` waddles `400–403` | Arena transfer + `cjms` + shared `sw` start |

Outbound packets use expanded names (`StartCardMatchPacket`, `StartCardJitsuFireMatchPacket`, `CardJitsuFireGameMovePacket`). No raw `%xt%` f-strings in domain.

## MatchRules

`CardJitsuFireMatchRules` (`rules_key=card_jitsu_fire`) — Fire board / energy / battle engine (see [card-jitsu-fire-board.md](./card-jitsu-fire-board.md)):

- Inbound `is` / `cb` / `ct` / `co` / `cc` / `ir`
- Subtoken-first Fire `zm` fan-out + seat-private `gz`
- Forfeit assigns podium place; last energy standing wins

Registered via `BuiltinCardJitsuFireMatchRulesModule` on the trusted `#47` `ModuleRegistry`.

## Id remaps

Timeline Fire mats `{300–303}` collide with Cove Treasure Hunt tables `300–307` already on Times.io. Fire mats seed as MatchService waddles **`400–403`** (seat counts `2/2/3/4`) while keeping client room/arena ext ids `812` / `997` / Sensei `953`.

## Out of scope

- Water Sensei / Water mats (see [card-jitsu-water-sensei-stubs.md](./card-jitsu-water-sensei-stubs.md))
- Snow board / Tusk engine (Snow **world entry** stubs: see [card-jitsu-snow-entry-stubs.md](./card-jitsu-snow-entry-stubs.md))
- Power cards, live crumb deal catalogs, Fire XP beyond existing `ni#gfl`
- Sensei AI depth beyond thin board auto-helpers
- Sled Racing waddle→arena match-loop polish
