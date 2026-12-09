# Ice Fishing score / rules / stamps

**Status:** real solo rules for room **904** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline solo `zo` settle + Club Penguin wiki gameplay primary (wiki verifies Timeline); MIT Houdini `zo` stamp end-screen shape secondary. No GPL Timeline source pasted.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `904` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout.

## Scoring (Timeline + wiki)

| Rule | Value |
|------|-------|
| Yellow / Fluffy fish | **4** coins (wiki post-2007) |
| Gray fish | **8** coins (Flashing Lure rod required) |
| Mullet bonus | **100** coins (after **60** fish) |
| Max fish | **64** (wiki ceiling) |
| Starting worms | **3**; cans of worms add bait (do not erase a prior loss for Worm Win) |
| Jellyfish / shark / crab | From **5** / **19** / **37** fish caught |
| Client score encoding | Wiki coins × **10** (Bean Counters-style) |
| Coin credit | Timeline solo settle → **÷10** (`round`) |

Domain type: `IceFishingRules` / `SoloGameRulesKey.ICE_FISHING` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

Houdini lists 904 in `default_score_games` (raw 1:1) — Times.io follows **Timeline** primary (`round(score/10)`).

## Stamps surface

CP games catalog `stamp_group_id` **52** (Disney Ice Fishing stamps). Default `stamp_ids` bind public crumbs **372–390**. Owning the full group **doubles** settle coins (Timeline). Houdini-shaped `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

Stamp *kinds* (`IceFishingStampKind`) document wiki criteria; clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (Cart Surfer parallel)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
