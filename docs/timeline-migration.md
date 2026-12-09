# Timeline → Times.io data migration

**Status:** partial — identity + adjacent ownership/social mappers (not a full dump)  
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

# Adjacent ownership / social wave (after penguins + content catalogs)
uv run python -m timesio.migrate --dry-run --entities inventory,assets,igloo_homes,igloo_placements,friendships
```

| Env | Meaning |
|-----|---------|
| `TIMESIO_MIGRATE_SOURCE_MYSQL_DSN` | Timeline MySQL DSN (`mysql+aiomysql://…/dbname`) |
| `TIMESIO_MIGRATE_TARGET_POSTGRES_DSN` | Times.io Postgres DSN (`postgresql+asyncpg://…/dbname`) |
| `TIMESIO_MIGRATE_MODE` | `dry_run` (default) \| `apply` |
| `TIMESIO_MIGRATE_ENTITIES` | CSV entity keys (default `penguins`) |
| `TIMESIO_MIGRATE_BATCH_SIZE` | Fetch batch size (default `500`) |

**Apply prerequisites:** seed Times.io content catalogs (`items`, `furniture_types`, `igloo_types`, `floors`, `locations`) and migrate `penguins` before ownership/social entities. Prefer entity order: `penguins` → `inventory` / `assets` / `friendships` → `igloo_homes` → `igloo_placements`.

## Proven paths

### `penguins`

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

### `inventory`

| Timeline MySQL | Times.io Postgres |
|----------------|-------------------|
| `inventories.penguin_id` | `inventory.penguin_id` |
| `inventories.item` | `inventory.item_id` |
| `inventories.purchased` | `inventory.acquired_at` |

### `assets`

| Timeline `assets.type` | Times.io table |
|------------------------|----------------|
| `f` (+ `quantity`) | `owned_furniture` |
| `i` | `owned_igloo_types` |
| `fl` | `owned_floors` |
| `l` | `owned_locations` |

`item` → catalog FK id on the target table. Duplicate furniture rows in a batch are quantity-summed.

### `igloo_homes` / `igloo_placements`

Active home only: join `igloos` where `penguins.igloo = igloos.id` (Times.io is 1:1 `igloo_homes`).

| Timeline | Times.io |
|----------|----------|
| `igloos.type` | `igloo_homes.igloo_type_id` |
| `igloos.floor` (`0` → NULL) | `igloo_homes.floor_id` |
| `igloos.music` (`0` → NULL) | `igloo_homes.music_id` |
| `igloos.location` (`0` → NULL) | `igloo_homes.location_id` |
| `igloos.locked` | `privacy_code` (`1` → `friends`, `0` → `open`) |
| `igloo_furnitures.*` (active home) | `igloo_placements` (replace-per-penguin on apply) |

### `friendships`

| Timeline MySQL | Times.io Postgres |
|----------------|-------------------|
| `friends.penguin_id` | `friendships.penguin_id` |
| `friends.friend` (SWID → `penguins.id`) | `friendships.friend_id` |
| (accepted buddy) | `status_code=accepted` |

`bff` is preview-only (Friends-cp side-channel; not a `friendships` column). Pending `requests` / `ignores` are follow-ups.

### Password policy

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
  util.py           # Shared row coercions
  mappers/
    penguins.py
    inventory.py
    assets.py
    igloo_homes.py
    igloo_placements.py
    friendships.py
```

## Explicit non-goals (this track)

- Full table dump / every Timeline relation
- Runtime dual-write or MySQL in the world process
- Kafka / Firebase / untrusted plugin loader
- Legacy password login verify/rehash
- `avatars` outfit merge, `coins` ledger wave, bans, pending requests, ignores (follow-ups)

## Tests

- `tests/unit/test_migrate_config.py` — DSN / mode validation
- `tests/unit/test_migrate_penguins.py` — identity map + dry-run runner
- `tests/unit/test_migrate_inventory.py` / `test_migrate_assets.py` / `test_migrate_igloo.py` / `test_migrate_friendships.py`
- `tests/unit/test_migrate_legacy.py` — legacy password markers

## Follow-ups

1. Legacy password verify-on-login → Argon2id rehash (or operator reset tooling)
2. Next entity waves: `avatars` → `penguin_profiles` outfit slots, `coins` → ledger + balance, bans, ignores / requests
3. Optional `scripts/migrate-timeline.sh` thin wrapper once ops runbooks harden
