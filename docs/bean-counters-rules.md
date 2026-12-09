# Bean Counters score / rules / stamps

**Status:** real solo rules for room **901** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Club Penguin wiki primary; MIT Houdini `default_score_games` / `zo` stamp end-screen secondary; no GPL Timeline source.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `901` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout.

## Scoring (wiki + Houdini)

| Rule | Value |
|------|-------|
| Points per bag | **5** |
| Level 1 target | **20** bags (**100** points) |
| Levels | **5** trucks; hazards unlock anvil→fish→flower pot |
| Max carry | **5** bags |
| Starting lives | **3**; extra lives on levels **3** and **5** |
| Completion bonus | **60** coins (encoded as `+600` client score) |
| Bag secret | **50** coins per bag held across truck unload |
| Coin credit | Not in Houdini `default_score_games` → **÷10** (Times.io `round`) |

Domain type: `BeanCountersRules` / `SoloGameRulesKey.BEAN_COUNTERS` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo` (`timesio.domain.games.end_stamp`).

## Stamps surface

Classic Disney Club Penguin listed Bean Counters as **Stamps awarded: No**. Default `stamp_ids=()` still emits Houdini-shaped `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

When a remake catalog binds `stamp_ids`, owning the full group **doubles** settle coins (Houdini). Remake stamp *kinds* (`BeanCountersStampKind`) document wiki criteria for later catalog mapping — they are not Disney stamp-id claims. Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
