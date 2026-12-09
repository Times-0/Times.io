# Thin Ice score / rules / stamps

**Status:** real solo rules for room **909** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline solo `zo` settle + Club Penguin wiki primary (wiki verifies Timeline); MIT Houdini `zo` stamp end-screen field shape secondary. No GPL Timeline source copied.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `909` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout. End-screen stays in the arcade until `z#lz` (Times.io session spine; Timeline auto-restored on `zo`).

## Scoring (Timeline + wiki)

| Rule | Value |
|------|-------|
| Coin credit | Timeline solo `Game` settle → **`round(score / 10)`** |
| Tile points | **1** point per melted ice tile |
| Level fully solved | Tile points **×2** |
| Solved on first try | Tile points **×3** |
| Coin bag | **100** points each (max **33**) |
| Max tiles / levels | **2079** / **19** (classic wiki listed 18 historically) |
| Non-members | First **10** levels only (wiki) |
| Quick-clear bonus | Client “Solved Game Quickly” points (additive) |

Domain type: `ThinIceRules` / `SoloGameRulesKey.THIN_ICE` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

Perfect first-try clear (excl. quick bonus): `2079×3 + 33×100 = 9537` → **954** coins; all-stamps double → **1908**.

## Stamps surface

Timeline crumbs bind Thin Ice `stamp_group_id` **16** (Disney ids **63–71**). Default `stamp_ids` is that group; owning the full group **doubles** settle coins (Timeline + wiki). `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

Stamp *kinds* (`ThinIceStampKind`) document wiki criteria (coin-bag ladders, Iced Treasure, Ice Bonus 480 tiles, Ice Trekker, All Coin Bags, Ice Master). Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (pipeline 6b pack continues beyond Thin Ice)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
