# Pizzatron 3000 score / rules / stamps

**Status:** real solo rules for room **910** (replaces stub-only score path)  
**Constraint:** Apache-2.0 clean-room — Timeline solo `zo` settle + Club Penguin wiki primary (wiki verifies Timeline); MIT Houdini `zo` stamp end-screen field shape secondary. No GPL Timeline source copied.

## Wire (unchanged opcodes)

| Opcode | Role |
|--------|------|
| `j#jg` `910` | Enter arcade (shared solo session) |
| `z#zo` `<score>` | Settle coins + **stamp end-screen fields** |
| `z#lz` | Leave → restore previous place |

Outbound uses `GameOverPacket` (no raw `%xt%` f-strings in domain). AS2 and AS3 share the same `zo` stamp layout. End-screen stays in the arcade until `z#lz` (Times.io session spine; Timeline auto-restored on `zo`).

## Scoring (Timeline + wiki)

| Rule | Value |
|------|-------|
| Coin credit | Timeline solo `Game` settle → **`round(score / 10)`** |
| Modes | **Normal** (Pizzatron) / **Candy** (Candytron 3000) |
| Coins per correct pizza | **5** normal / **10** candy |
| Mistakes | Max **5** (wrong pizza remade; no coin penalty) |
| Correct pizzas | Max **40** (game ends on 40 successful or 5 mistakes) |
| Tip streak | Starts on **5th** consecutive correct at **10** coins; **+5** every further five; cap **35** |
| Perfect ceilings | **1085** normal / **1285** candy (wiki + Help Force) |
| Client score | Wiki coins × **10** so Timeline ÷10 yields wiki coins |

Domain type: `PizzatronRules` / `SoloGameRulesKey.PIZZATRON` on `MiniGameDefinition`. Shared stamp end-screen type: `GameEndStampInfo`.

Houdini typically leaves 910 off `default_score_games` (÷10 path) — Times.io follows **Timeline** primary (`round(score/10)`).

## Stamps surface

Timeline crumbs bind Pizzatron 3000 `stamp_group_id` **54** (Disney ids **392–410** even). Default `stamp_ids` is that group; owning the full group **doubles** settle coins (Timeline + Houdini). `zo` fields:

`%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%`

Stamp *kinds* (`PizzatronStampKind`) document wiki criteria (Food Fiasco, Just Dessert, Chef's Hat, Spice Sea, Cocoa Beans, Fiery Squids, Candy Land, Pizza Chef, Pizza Master, Dessert Chef). Clients still earn via existing `st#sse`.

## Out of scope

- Other arcade titles’ real engines (Catchin' Waves next in 6b pack)
- Card-Jitsu / EPF missions
- Live coin-overdose Redis ban path
