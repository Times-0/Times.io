# Card-Jitsu Fire board MatchRules

**Status:** board engine beyond Sensei / mat entry stubs [#75](https://github.com/Times-0/Times.io/pull/75)  
**Constraint:** Apache-2.0 clean-room — Timeline + Club Penguin wiki primary; MIT Houdini secondary; no Timeline GPL copied.

## Surfaces

| Piece | Role |
|-------|------|
| `rules_key=card_jitsu_fire` | `CardJitsuFireMatchRules` on Dojo Fire mats `400–403` + Fire Sensei |
| Inbound `z#zm` | `is` / `cb` / `ct` / `co` / `cc` / `ir` (joined with `\|`) |
| Outbound Fire `zm` | `CardJitsuFireGameMovePacket` — subtoken-first (`is`, `ub`, `sb`, `rb`, `nt`, `cz`, …) |
| `z#gz` | Seat-private snapshot via `wire_state_for_seat` (includes deck CSV) |
| Entry (unchanged) | Room-gated `jsen` `953`, `cjms` mat fill → arena `997` |

## Board semantics

- 16-tile outer ring; start energy **6**; hands of **5** synthetic cards (live deal catalog deferred).
- Spin `1–6` → land clockwise / anticlockwise → element trump (`bt`), cycle trump pick (`ct`), battle tile / occupied duel (`be`).
- Trump: matching-element values; winners keep energy; losers −1; nobody matching → all −1 (wiki).
- Duel: classic elemental RPS; winner +1 / loser −1.
- Last seat with energy > 0 wins; place scores `100` / `50` / `30` / `0` (MatchSettler ÷10).

## Out of scope

- Water / Snow boards
- Classic deal / power-card catalogs (separate worker)
- Sensei AI depth (rank-gated unbeatable picks) beyond thin auto helpers
- 22s auto-play timeouts / stamps / Fire XP / `nr`
