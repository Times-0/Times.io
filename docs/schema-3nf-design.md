# Postgres schema 3NF design (green)

Canonical copy also lives in the Times.io project store:
`/cursor/stores/bc-dd463132-14d5-4ace-849f-322ace37b4ad/docs/schema-3nf-design.md`.

**Status:** locked design for Phase A foundations (2026-12-07 PT).  
**Constraint:** 3NF green schema — not a Timeline MySQL clone.

## Core tables

| Table | Theme |
|-------|-------|
| `penguins` | Identity + auth only |
| `penguin_profiles` | Nickname, language, outfit slots, moderator level |
| `memberships` | Time-bounded membership windows |
| `bans` | Ban events (reason, issuer, window, revoke) |
| `coin_balances` | Cached balance (ledger is SoR) |
| `coin_ledger` | Append-only deltas (`reason_code` enum values) |
| `worlds` | Durable world registry |

## Explicitly not Postgres (world + room)

- Room catalog → crumb JSON / `RoomDefinition`
- Occupancy / broadcast → world memory
- Presence / confirm tokens / population → Redis

## Migration

Alembic `20261208_0003_schema_3nf_core` backfills from the stub `penguins` columns, then drops demoted fields (`nickname`, `moderator`, `is_member`, `coins_balance`, `language`, `color`, `banned_until`).
