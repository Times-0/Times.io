# Timeline → Times.io data migration

**Status:** foundation scaffold (not a full dump of all tables)  
**Date:** 2026-12-08 (America/Los_Angeles)  
**Entry:** `python -m timesio.migrate` (default **dry-run**)

## Intent

Operators who need Timeline MySQL data get an **explicit, offline** migration into the Times.io **green 3NF Postgres** schema. This is **not** a MySQL/`*line` clone and **not** a runtime dependency on Timeline.

Clean-room rule: mappers read Timeline **row shapes** (behavior/data oracle) and write Times.io ORM tables. No GPL Timeline source is copied into this package.

## Stack

| Piece | Choice |
|-------|--------|
| Config | Pydantic Settings (`TIMESIO_MIGRATE_*`) |
| Source | SQLAlchemy async + **aiomysql** (`mysql+aiomysql://…`) |
| Target | SQLAlchemy async + **asyncpg** (`postgresql+asyncpg://…`) |
| Framework | Mapper protocol + dry-run / apply runner |
| Passwords | Legacy MD5 stored as `$timesio$legacy-md5$<hex>` — **not** valid Argon2id |

## CLI

```bash
# Dry-run (default): map + sample report, no Postgres writes
uv run python -m timesio.migrate --dry-run --json

# Apply penguins identity path into Postgres (idempotent upsert)
uv run python -m timesio.migrate --apply --entities penguins
```

| Env | Meaning |
|-----|---------|
| `TIMESIO_MIGRATE_SOURCE_MYSQL_DSN` | Timeline MySQL DSN (`mysql+aiomysql://…/dbname`) |
| `TIMESIO_MIGRATE_TARGET_POSTGRES_DSN` | Times.io Postgres DSN (`postgresql+asyncpg://…/dbname`) |
| `TIMESIO_MIGRATE_MODE` | `dry_run` (default) \| `apply` |
| `TIMESIO_MIGRATE_ENTITIES` | CSV entity keys (default `penguins`) |
| `TIMESIO_MIGRATE_BATCH_SIZE` | Fetch batch size (default `500`) |

## Proven sample path: `penguins`

| Timeline MySQL | Times.io Postgres |
|----------------|-------------------|
| `penguins.id` | `penguins.id` (preserved for later FK waves) |
| `penguins.username` | `penguins.username` |
| `penguins.password` (MD5 hex) | `penguins.password_hash` = `$timesio$legacy-md5$…` |
| `penguins.swid` | `penguins.swid` (generated braced UUID if empty) |
| `penguins.email` | `penguins.email` (empty → NULL) |
| `penguins.create` | `penguins.created_at` |
| `penguins.nickname` | `penguin_profiles.nickname` |
| `penguins.moderator` | `penguin_profiles.moderator` |

Outfit slots / avatars join, coin ledger, inventory, bans, etc. are **out of this scaffold** — add as separate mappers once the framework is proven in ops.

### Password policy (scaffold)

- Times.io auth remains **Argon2id-only** at the login boundary.
- Migrated markers do **not** authenticate until a dedicated **legacy-verify + rehash** or **force-reset** track lands.
- Do not copy raw MD5 into `password_hash` without the `$timesio$legacy-md5$` prefix.

## Layout

```text
src/timesio/migrate/
  __main__.py       # CLI entry
  config.py         # MigrationSettings
  framework.py      # Mapper protocol + reports
  source.py         # AsyncMysqlSource + MemoryMysqlSource
  runner.py         # Dry-run / apply orchestration
  legacy.py         # MD5 marker encode/decode
  mappers/
    penguins.py     # Sample identity + profile mapper
```

## Explicit non-goals (this PR)

- Full table dump / ordering of every Timeline relation
- Runtime dual-write or MySQL in the world process
- Arcade / match / game file changes
- Automatic merge of open arcade packs

## Tests

- `tests/unit/test_migrate_config.py` — DSN / mode validation
- `tests/unit/test_migrate_penguins.py` — pure map + dry-run runner (memory MySQL)
- `tests/unit/test_migrate_legacy.py` — legacy password markers

## Follow-ups

1. Legacy password verify-on-login → Argon2id rehash (or operator reset tooling)
2. Next entity waves: `avatars` outfit slots, `coins` → ledger + balance, bans, inventory
3. Optional `scripts/migrate-timeline.sh` thin wrapper once ops runbooks harden
