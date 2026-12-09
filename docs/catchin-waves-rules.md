# Catchin' Waves score / rules / stamps

**Status:** real solo rules for room **912** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline solo `zo` settle + Club Penguin wiki primary (wiki verifies Timeline); MIT Houdini `zo` stamp end-screen field shape secondary. No GPL Timeline source copied.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `912` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout. End-screen stays in the arcade until `z#lz` (Times.io session spine; Timeline auto-restored on `zo`).

## Scoring (Timeline + wiki)

| Rule | Value |
|------|-------|
| Coin credit | Timeline solo `Game` settle → **`round(score / 10)`** (912 is **not** treated as Houdini RAW here) |
| Starting lives | **3** (board + two spares) |
| Modes | Surf Lesson / Freestyle / Competition / Survival |
| Single-key aerial | **10** points |
| Two-key named tricks | **20** points (Icebreaker, Coastal Kick, Blender, Lazy Wave, Backstand, Surf Fever) |
| Flip / Grind / Tube / Spin | Duration-scaled (floors **30** / **20** / **20** / **20**) |
| Red puffle jump bonus | Up to **3** points per jump (not in Survival) |
| Survival distance | Help Force **20 000** points → **2000** coins before prize |
| Survival complete prize | **500** coins (**5000** client points) |
| Shark cue | ~**20 000** Survival points |

Domain type: `CatchinWavesRules` / `SoloGameRulesKey.CATCHIN_WAVES` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

Houdini lists 912 in `default_score_games` (raw 1:1) — Times.io follows **Timeline** primary (`round(score/10)`).

## Stamps surface

Timeline crumbs bind Catchin' Waves `stamp_group_id` **15** (Disney ids **93–114**). Default `stamp_ids` is that group; owning the full group **doubles** settle coins (Timeline + Houdini). `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

Stamp *kinds* (`CatchinWavesStampKind`) document wiki criteria (First Trick, Graduate, Trick Star, tube/grind/spin ladders, Shark!, Survivor, …). Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (Pizzatron / Aqua Grabber next in 6b pack)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
