# Aqua Grabber score / rules / stamps

**Status:** real solo rules for room **916** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline solo `zo` settle + Club Penguin wiki primary (wiki verifies Timeline); MIT Houdini `zo` stamp end-screen field shape secondary. No GPL Timeline source copied.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `916` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout. End-screen stays in the arcade until `z#lz` (Times.io session spine; Timeline auto-restored on `zo`).

## Scoring (Timeline + wiki)

| Rule | Value |
|------|-------|
| Coin credit | Timeline solo `Game` settle → **`round(score / 10)`** (916 is **not** treated as Houdini RAW here) |
| Starting lives | **3** |
| Areas | Clam Waters / Soda Seas (Soda members-only on classic Disney) |
| Missions | Main treasure → Rare treasure → No-life → Time trial → Compressed air |
| Clam time trial | **60** seconds (wiki) |
| Soda time trial | **240** seconds (wiki; Help Force cites ~3 min) |
| Client score | Wiki coins × **10** so Timeline ÷10 yields wiki coins |

### Wiki treasure coins (returned to net)

| Treasure | Coins |
|----------|------:|
| Pearl-shaped rock | 1 |
| White pearl | 25 (×4 = 100) |
| Black pearl | 50 |
| Cream soda barrel | 50 (×5 = 250) |
| Crab gold | 20 (×10 = 200) |
| Fluffy | 200 |
| Grand pearl | 300 |
| Emerald | 500 |
| Amethyst | 600 |
| Mullet | 1000 |
| Worm | 0 (stamp bait; wiki lists no coin value) |

Emerald and crab gold are mutually exclusive (wiki crab path). Help Force cites ~**2350** coins / **4700** with all stamps doubled as a practical high-score band.

Domain type: `AquaGrabberRules` / `SoloGameRulesKey.AQUA_GRABBER` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

Houdini lists 916 in `default_score_games` (raw 1:1) — Times.io follows **Timeline** primary (`round(score/10)`).

## Stamps surface

Timeline crumbs bind Aqua Grabber `stamp_group_id` **13** (Disney ids **72–89**, **91–92** — 20 stamps). Default `stamp_ids` is that group; owning the full group **doubles** settle coins (Timeline + Houdini). `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

Stamp *kinds* (`AquaGrabberStampKind`) document wiki criteria (Squid Spotter, Aqua Puffle, Clam/Soda Success/Master/Compress/Pressure/Timer, Pearl Capture, treasures, worm/fluffy/mullet, …). Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (Paint By Letters books 917–919 next in 6b pack)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
