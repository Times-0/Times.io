# Jet Pack Adventure score / rules / stamps

**Status:** real solo rules for room **906** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline solo `zo` settle + Club Penguin wiki primary (wiki verifies Timeline); MIT Houdini `zo` stamp end-screen field shape secondary. No GPL Timeline source copied.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `906` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout. End-screen stays in the arcade until `z#lz` (Times.io session spine; Timeline auto-restored on `zo`).

## Scoring (Timeline + wiki)

| Rule | Value |
|------|-------|
| Coin credit | Timeline solo `Game` settle → **`round(score / 10)`** (906 is **not** treated as Houdini RAW here) |
| Levels | **5** |
| Starting lives | **2** (current pack + spare) |
| Coin pickups | **1** / **10** coin sprites |
| Fuel bonus | Linear **0–50** coins per completed level (100% fuel → 50) |
| Ace Pilot bonus | **1000** coins for finishing all levels with **0** coin pickups (no green puffle) |
| Fuel cans / level | **5 / 4 / 5 / 8 / 4** (26 total) |
| 1-ups | **4** total (levels 2–5) |
| Client score | Wiki coins × **10** so Timeline ÷10 yields wiki coins |

Domain type: `JetPackRules` / `SoloGameRulesKey.JET_PACK` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

Houdini lists 906 in `default_score_games` (raw 1:1) — Times.io follows **Timeline** primary (`round(score/10)`).

## Stamps surface

Timeline crumbs bind Jet Pack Adventure `stamp_group_id` **11** (Disney ids **37–50**, **202–205**). Default `stamp_ids` is that group; owning the full group **doubles** settle coins (Timeline + Houdini). `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

Stamp *kinds* (`JetPackStampKind`) document wiki criteria (Lift Off, Fuel Rank 1–5, Kerching!, Ace Pilot, Puffle Pilot/Bonus/Plus/Boost, …). Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (pipeline 6b pack continues beyond Jet Pack)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
