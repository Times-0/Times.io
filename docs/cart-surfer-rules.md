# Cart Surfer score / rules / stamps

**Status:** real solo rules for room **905** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline solo `zo` settle + Club Penguin wiki primary (wiki verifies Timeline); MIT Houdini `zo` stamp end-screen field shape secondary. No GPL Timeline source copied.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `905` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout. End-screen stays in the arcade until `z#lz` (Times.io session spine; Timeline auto-restored on `zo`).

## Scoring (Timeline + wiki)

| Rule | Value |
|------|-------|
| Coin credit | Timeline solo `Game` settle → **`round(score / 10)`** (905 is **not** treated as Houdini RAW here) |
| Starting lives | **3** |
| Flip / Spin / Handstand / Run | **100** / **80** / **80** / **80** points |
| Leap / Slam / Surf Jump / Turn | **50** / **30** / **20** / **10** |
| Surf Turn / Cart Grind | Duration-scaled (floors **15** / **20**) |
| Repeat same trick | Points **halved** until a different trick (Cart Grind exempt) |
| Crash | Voids that event’s points |

Domain type: `CartSurferRules` / `SoloGameRulesKey.CART_SURFER` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

## Stamps surface

Timeline crumbs bind Cart Surfer `stamp_group_id` **28** (Disney ids **206–228**). Default `stamp_ids` is that group; owning the full group **doubles** settle coins (Timeline + Houdini). `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

Stamp *kinds* (`CartSurferStampKind`) document wiki criteria (Great Balance, Cart Pro/Expert/Master, Trick Master, …). Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
