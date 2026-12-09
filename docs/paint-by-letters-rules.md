# Paint By Letters score / rules / stamps

**Status:** real solo rules for rooms **917–919** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline crumbs + Club Penguin wiki coin tables primary (wiki verifies Timeline room ids / empty stamp group); MIT Houdini `default_score_games` RAW + `zo` stamp end-screen field shape secondary. No GPL Timeline source copied.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `917` / `918` / `919` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout. End-screen stays in the arcade until `z#lz` (Times.io session spine; Timeline auto-restored on `zo`).

## Books

| Room | Timeline key | Title | Base | Bonus | All-found | Max |
|------|--------------|-------|------|-------|-----------|-----|
| **917** | `book1` | My Puffle | **50** | **5 × 20** | **100** | **250** |
| **918** | `book2` | Burnt Out Bulbs | **220** | **7 × 40** | **300** | **800** |
| **919** | `book3` | Lime Green Dojo Clean | **160** | **8 × 60** | **300** | **800** |

Lime Green Dojo Clean raw sum is **940** (160+480+300); wiki / Help Force end-screen **caps at 800**.

Quit early (incomplete book): wiki / Disney Online Worlds → **bonus coins found only** (no base, no all-found).

## Scoring settle

| Rule | Value |
|------|-------|
| Coin credit | Houdini `default_score_games` lists **917–919** → **RAW 1:1** (client score = coins) |
| Soft anti-cheat | Reject score above the book max (250 / 800 / 800) |
| Timeline note | Generic Timeline `handleGameOver` uses `round(score/10)` for all solo `Game` rooms; applying that to wiki coin scores would under-credit — Times.io follows **wiki + Houdini RAW** here |

Domain type: `PaintByLettersRules` / shared `SoloGameRulesKey.PAINT_BY_LETTERS` on all three `MiniGameDefinition`s. Shared stamp end-screen type: `GameEndStampInfo`.

## Stamps surface

Timeline crumbs bind `stamp_group_id` **0** for all three books (classic Disney awarded **no** Paint By Letters stamps). Default `stamp_ids=()` still emits Houdini-shaped `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

When a remake catalog binds `stamp_ids`, owning the full group **doubles** settle coins (Houdini). Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (Aqua Grabber next in 6b pack)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
