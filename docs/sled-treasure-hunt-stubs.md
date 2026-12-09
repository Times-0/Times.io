# Sled Racing + Treasure Hunt MatchRules stubs

**Status:** thin `MatchRules` + table/waddle binding (sibling to Find Four / Mancala / Card-Jitsu)  
**Constraint:** Apache-2.0 clean-room — MIT Houdini + public CP Protocol wiki contracts; no Timeline GPL.

## MatchRules

| Rules key | Module | Binding |
|-----------|--------|---------|
| `sled` | `domain/match_rules/sled.py` | Ski Hill (`230`) waddles `100–103` → arena `999` |
| `treasure_hunt` | `domain/match_rules/treasure_hunt.py` | Cove (`422`) tables `300–307` |

Registered via `BuiltinSledMatchRulesModule` + `BuiltinTreasureHuntMatchRulesModule` on the trusted `#47` `ModuleRegistry` (wrapped in `IsolatedMatchRules` when isolation is on). `StubMatchRules` stays the default for the Town stub waddle.

### Sled Racing

- Move tokens: `pos|<x>|<y>|<time>`, bare `x|y|time`, or Timeline `seat|x|y|time`; `finish` / inbound `z#zo` claims next place
- Finish-order payouts sized for `MatchSettler` ÷10 → Houdini coins `[20, 10, 5, 5]`
- Seat counts: track `100`→4, `101`→3, `102`/`103`→2
- Entry: existing `z#jw` / `w#jx` (no new XT opcodes)
- **Waddle→arena active match XT loop** covered: fill → `sw` arena `999` (READY) → `z#jz`/`uz` → `sz Sled` → `z#zm`/`gz` → `zo`/`leave`/`cz`. Integration: `tests/unit/test_sled_waddle_match_loop.py`.

### Treasure Hunt

- Move tokens: `right|<i>` / `down|<i>` (or Houdini `movie|direction|index`)
- Seat 0 digs rows; seat 1 digs columns; cell reveals after both axes dug
- Deterministic stub board (diagonal coins + one gem + one emerald); 12 turns
- Shared winnings ×10 for `MatchSettler` ÷10
- Entry: existing `a#jt` / table match path (no new XT opcodes)
- **Table→active match XT loop** covered: `a#jt` → `z#jz`/`uz` → `sz TreasureHunt` → `z#zm`/`gz` → leave/`zo` (shared pot; forfeit awards remaining player pot-so-far). Integration: `tests/unit/test_treasure_hunt_table_match_loop.py`. Compact Houdini-shaped `gz` kept (Timeline-rich string deferred).

## Coordination

Dojo Card-Jitsu mats use TableService ids `310–313` (Dojo Court) so Ski Hill can own classic sled track waddle ids `100–103` under `MatchService`'s global waddle keyspace (room-scoped keys remain deferred).

## Out of scope

- Full client-auth sled physics / stamp awards
- Treasure Hunt RNG map + stamp thresholds / Timeline-rich `gz` layout
