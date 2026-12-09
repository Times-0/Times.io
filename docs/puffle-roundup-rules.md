# Puffle Round-Up score / rules / stamps

**Status:** real solo rules for room **902** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Club Penguin wiki primary; MIT Houdini `default_score_games` / `zo` stamp end-screen secondary; no GPL Timeline source.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `902` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout.

## Scoring (wiki + Houdini)

| Rule | Value |
|------|-------|
| Round timer | **120** ticks (wiki half-seconds after 2007 double-coin) |
| Classic field | **10** puffles (one per classic color) |
| Client score | `puffles_caught × seconds_remaining` |
| Coin credit | Not in Houdini `default_score_games` → **÷10** (Times.io `round`) |
| Escape | Edge-driven puffles are lost for the round |
| Wander | Remake: after level **3**, puffles may move / flee on their own |

Domain type: `PuffleRoundUpRules` / `SoloGameRulesKey.PUFFLE_ROUNDUP` on `MiniGameDefinition`.

Classic speed / sensitivity table (wiki): White 5/40 … Orange/Brown 12/110 — see `PUFFLE_ROUNDUP_STATS`.

## Stamps surface

Classic Disney Club Penguin listed Puffle Round-Up as **Stamps awarded: No** (`stamp_group_id` 0). Default `stamp_ids=()` still emits Houdini-shaped `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

When a remake catalog binds `stamp_ids`, owning the full group **doubles** settle coins (Houdini). Remake stamp *kinds* (`PuffleRoundupStampKind`) document wiki criteria (Full Roundup, Nick of Time, Ultimate Herder, …) for later catalog mapping — they are not Disney stamp-id claims. Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (Hydro-Hopper is TI-92)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
