# Card-Jitsu Water board MatchRules

**Status:** Water waterfall board engine (beyond Sensei / mat entry stubs [#76](https://github.com/Times-0/Times.io/pull/76))  
**Constraint:** Apache-2.0 clean-room — Timeline Water wire tokens + Club Penguin wiki PRIMARY; MIT Houdini `CardJitsuWaterLogic` secondary; no Timeline GPL copied.

## Behavior

| Surface | Semantics |
|---------|-----------|
| Board | 5 columns (2p) / 7 columns (3–4p); rows drift toward the waterfall; gong on the far end |
| Cells | Element ints `0/1/2` (fire/water/snow) + amount `0–20`; empty `3` |
| Inbound `z#zm` | Timeline codes `103` ready, `110` select card, `120` move, `121` throw; test ticks `cycle_row` / `cycle_card` (no live asyncio timer yet) |
| Throw | Counter-element shrinks; same grows / plants; weak element fails (`pf`); value ≥9 also nudges neighbors |
| Win | Reach gong row (`pm` then `gw`) or last penguin standing after falls (`pk`) |
| Settle | Place scores 100 / 50 / 30 / 0 → MatchSettler ÷10 coins |

## Wire

Outbound Water commands use expanded :class:`~timesio.protocol.packets.CardJitsuWaterGameMovePacket`:

`%xt%zm%<cmd>&<arg>&…%`

Shared AS2/AS3 layout (no capability fork). Commands include `bi` / `bv` / `cv` / `ci` / `pi` / `po` / `tt` / `br` / `ca` / `cp` / `pf` / `pt` / `pm` / `gw` / `pd` / `pk`.

Private hands (`ci` / `ca` / `cp` / `pf`) unicast via `MatchInputResult.private_follow_ups`.

See also [card-jitsu-water-sensei-stubs.md](./card-jitsu-water-sensei-stubs.md).

## Out of scope

- Live 7s / 2s asyncio velocity timers (use `cycle_row` / `cycle_card` in tests)
- Sensei AI, stamps / Water XP / `nr`, live crumb card SoR
- Fire board (TI-88) and Snow board
