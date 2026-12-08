# Deferred core basics

**Status:** Phase A foundations close the honesty gap left after TI-12 / PR #4.  
Canonical project-store copy:
`/cursor/stores/bc-dd463132-14d5-4ace-849f-322ace37b4ad/docs/deferred-core-basics.md`.

## Closed (TI-12 / PR #4)

Login XML, protocol validation, presence seams, settings/admin, gateway phases, category handler routing — see store doc for the full closed list.

## Closed (Phase A — clarity bar + 3NF)

- Design docs: `docs/errors-and-bans-design.md`, `docs/schema-3nf-design.md`
- Ban/moderation/ledger enums; `BanActiveError` / `InsufficientFundsError`; `BanRecord`
- 3NF tables + Alembic `20261208_0003_schema_3nf_core`
- `ErrorPacket` accepts `WireError`

## Remaining (next slices — not unfinished basics)

- Phase B world+room vertical slice (join/leave/capacity/broadcast + `u#sp`/`sf`/`sa`/`se`/`ss`/`sb`) — this PR
- Auth confirm-token path + profile-backed `PlayerRuntime` load (still stubbed fabricate on `j#js`)
- Chat / match / later schema (inventory, igloo, …) per build priority + `docs/deferred-pipeline.md`
