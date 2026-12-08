# Postgres schema 3NF design (Phase A core)

Canonical **full** schema (catalogs, inventory, stamps, friends, igloo/puffle placeholders, moderation notes, store boundaries) lives in:

**[`docs/schema-architecture.md`](./schema-architecture.md)**

Project-store companion:
`/cursor/stores/bc-dd463132-14d5-4ace-849f-322ace37b4ad/docs/schema-3nf-design.md`.

**Status:** locked design for Phase A foundations (2026-12-07 PT); extended by full architecture doc.  
**Constraint:** 3NF green schema — not a Timeline MySQL clone.

## Core tables (Phase A)

| Table | Theme |
|-------|-------|
| `penguins` | Identity + auth only |
| `penguin_profiles` | Nickname, language, outfit slots, moderator level |
| `memberships` | Time-bounded membership windows |
| `bans` | Ban events (reason, issuer, window, revoke) |
| `coin_balances` | Cached balance (ledger is SoR) |
| `coin_ledger` | Append-only deltas (`reason_code` enum values) |
| `worlds` | Durable world registry |

## Explicitly not Postgres (world + room runtime)

- Live room **occupancy** / broadcast → world memory
- Presence / confirm tokens / population → Redis
- Live `internal_id` instances → world memory (`ext_id` is catalog on `places`)

Place / item / floor catalogs **are** Postgres SoR (secondary core); crumb JSON packs seed/import them — see architecture doc §1 and §4.

## Migration

- Alembic `20261208_0003_schema_3nf_core` — Phase A 3NF split + backfill.
- Alembic `20261208_0004_full_schema_catalogs` — catalogs + ownership + placeholders (`schema-architecture.md`).
