# Hydro-Hopper score / rules / stamps

**Status:** real solo rules for room **903** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Club Penguin wiki primary; MIT Houdini `default_score_games` / `zo` stamp end-screen secondary; no GPL Timeline source.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `903` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout.

## Scoring (wiki + Houdini)

| Rule | Value |
|------|-------|
| Points per dodge | **1** |
| Points per jump | **10** (inner tube); **20** with wakeboard (remake; classic wakeboard aesthetic-only) |
| Starting lives | **3** (cap **3**); life rings from level **2** |
| Gray buoy | From level **2**; cannot be jumped |
| Master level | **16** (remake stamp ceiling) |
| Coin credit | Not in Houdini `default_score_games` → **÷10** (Times.io `round`) |

Domain type: `HydroHopperRules` / `SoloGameRulesKey.HYDRO_HOPPER` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

## Stamps surface

Classic Disney Club Penguin listed Hydro-Hopper as **Stamps awarded: No**. Default `stamp_ids=()` still emits Houdini-shaped `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

When a remake catalog binds `stamp_ids`, owning the full group **doubles** settle coins (Houdini). Remake stamp *kinds* (`HydroHopperStampKind`) document wiki criteria for later catalog mapping — they are not Disney stamp-id claims. Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
