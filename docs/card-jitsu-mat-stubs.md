# Card-Jitsu mat / logic stubs

**Status:** typed stubs (beyond Sensei ``ni#`` entry [#31](https://github.com/Times-0/Times.io/pull/31))  
**Constraint:** Apache-2.0 clean-room — MIT Houdini + public CP Protocol wiki contracts; no Timeline GPL.

## Surfaces

| Opcode | Enum | Module | Role |
|--------|------|--------|------|
| `z#jmm` | `WaddleAction.JOIN_CARD_MATCHMAKING` | `handlers/ninja/matchmaking.py` | Enqueue; emit `jmm` / `tmm`; pair → `scard` |
| `z#lmm` | `WaddleAction.LEAVE_CARD_MATCHMAKING` | `handlers/ninja/matchmaking.py` | Leave queue (silent) |
| `z#jsen` | `WaddleAction.JOIN_SENSEI_MATCH` | `handlers/ninja/sensei_match.py` | Temporary Sensei mat + `scard` |
| `z#gwcj` | `WaddleAction.GET_CARD_JITSU_MAT` | `handlers/ninja/mat.py` | Ensure igloo mat waddle (ids clamped 200–300) |
| `z#zm` | `WaddleAction.SEND_MOVE` | `handlers/waddle/match.py` | Joins args into `pick\|f\|5` / `deal` tokens for rules |

Outbound packets use expanded names (`JoinCardMatchmakingPacket`, `StartCardMatchPacket`, …). No raw `%xt%` f-strings in domain.

## MatchRules

`CardJitsuMatchRules` (`rules_key=card_jitsu`) — thin simultaneous pick → elemental RPS judge → first to 3 round wins. Full deal / power-card / color-bank / Fire / Water engines stay deferred.

Registered via `BuiltinCardJitsuMatchRulesModule` on the trusted `#47` `ModuleRegistry`. Dojo Court mats `310–313` seed with this key (outside Ski Hill sled `100–103` and igloo clamp `200–300` under the global waddle id keyspace); temporary Sensei / matchmaking mats use arena `998`.

## Out of scope

- Full Card-Jitsu Fire / Water / Snow
- Real stamp awards / belt XP thresholds beyond Sensei entry
