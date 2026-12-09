# Card-Jitsu deal / hand / power cards

**Status:** classic mat `MatchRules` deepen (after color-bank [#64] + Dojo table loop [#73])  
**Constraint:** Apache-2.0 clean-room — Timeline + Club Penguin wiki primary; MIT Houdini `CardJitsuLogic` power-id mapping secondary; no Timeline GPL copied.

## Behavior

| Surface | Semantics |
|---------|-----------|
| `z#zm` `deal` | Fill seat hand to **5** from an in-match starter deck. Broadcast `GameMovePacket` with dealt `instance\|catalog\|e\|v\|c\|power` tokens. |
| `z#zm` `pick` + instance id | Play a card from hand. Completing simultaneous picks emits follow-up `power` / `judge` packets via `MatchInputResult.follow_up_moves`. |
| Power ids `1–18` | Wiki effects: reverse values, ±2, discard element/color, element replace, block element. On-played vs on-scored + current vs next round per client contract. |
| Color banks | Unchanged: bank original catalog element/color; win same×3 distinct colors or mixed f/w/s distinct colors. |

Live crumb / Postgres card ownership SoR stays deferred (`ni#gcd` bag is still Sensei entry only). Fire / Water / Snow **board** engines stay out of scope.

## Wire

Outbound uses expanded packet types (`GameMovePacket`, `GameStatePacket`) — no raw `%xt%` f-strings in domain. AS2/AS3 share the same `zm`/`gz` layout for this surface.

See also [card-jitsu-mat-stubs.md](./card-jitsu-mat-stubs.md).
