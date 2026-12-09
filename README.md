# Times.io

Clean-room **Apache-2.0** Club Penguin Private Server world, built for **Python 3.14** with **asyncio**.

This repository does **not** copy Timeline (GPL-3.0) source. Timeline is treated as a **behavior oracle** (wire opcodes, error codes, UX invariants) only. Implementation follows the Times.io system redesign: Postgres as system of record, Redis as first-class hot plane, and a shared domain kernel with thin AS2/AS3 adapters.

## Status

Pre-alpha. Primary **core + basics** include world/room foundations, OOP XT packets, typed handler routing, clarity-bar errors/3NF schema, **Argon2id login + Redis confirm + profile-backed `PlayerRuntime`**, chat (`m#sm` + moderation), and **match/waddle plumbing** (`z#` + stub `MatchRules`). Individual minigames stay deferred; Postgres content catalogs are secondary core.

## Stack

| Layer | Choice |
|-------|--------|
| Runtime | **Python 3.14** + asyncio (`TaskGroup`, `asyncio.timeout`) |
| Models / settings | Pydantic v2 + pydantic-settings |
| ORM | SQLAlchemy 2.0 async + asyncpg |
| Migrations | Alembic |
| Redis | redis.asyncio |
| Passwords | Argon2id (`argon2-cffi`) |
| Logging | structlog |
| Tests | pytest + pytest-asyncio |

`requires-python = ">=3.14"`. Tooling uses **uv** (`uv.lock`, `uv sync`, `uv run`). CI installs uv via `astral-sh/setup-uv` and syncs the locked environment on Python 3.14.

### Git note (SHA-256 object format)

This repository uses **Git SHA-256** object format (`extensions.objectFormat=sha256`). Local clones need a Git that supports SHA-256 (2.42+ recommended). Verify with:

```bash
git rev-parse --show-object-format   # expect: sha256
```

CI must use `actions/checkout@v6+` and sets `GIT_DEFAULT_HASH=sha256`. Older checkout versions init SHA-1 locally and fail with `mismatched algorithms: client sha1; server sha256`.

## Layout

```text
src/timesio/
  enums.py      # centralized StrEnums
  errors.py     # centralized wire errors + XT encode
  auth/         # Argon2id, confirm mint, profile PlayerRuntime load
  gateway/      # login + world TCP (NUL framing)
  protocol/     # XT packets, codec, typed router/handlers, adapters
  domain/       # OOP world + room engines (priority); module registry in extensions.py
  extensions/   # Trusted in-tree ExtensionModule packages (explicit startup register)
  sync/         # SYNC_MODE dispatcher (Postgres LISTEN/NOTIFY; Kafka/NATS → domain/event_bus stubs)
  migrate/      # Timeline MySQL → Times.io Postgres offline migration (dry-run default)
  infra/        # Postgres / Redis / typed rate limits / config
    models/     # SQLAlchemy mapped table classes
  content/      # crumbs loaders (stub)
  moderation/   # chat rules + LLM port (timeout fail-open)
tests/
  golden/       # protocol fixtures
  unit/
  integration/
```

## Config (env)

| Variable | Default | Meaning |
|----------|---------|---------|
| `CLIENT_MODE` | `cross` | `cross` \| `as2` \| `as3` |
| `SYNC_MODE` | `db_listen` | `events` \| `db_listen` \| `both` |
| `POSTGRES_DSN` | `postgresql+asyncpg://timesio:timesio@localhost:5432/timesio` | SQLAlchemy async DSN |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URL |
| `LOGIN_HOST` / `LOGIN_PORT` | `0.0.0.0` / `6112` | Login gateway |
| `WORLD_HOST` / `WORLD_PORT` | `0.0.0.0` / `9875` | World gateway |
| `WORLD_CAPACITY` | `200` | Reject with XT `e` 211 when full |

## Development

```bash
# Install Python 3.14 (if needed) and sync the locked env + project (editable)
uv python install 3.14
uv sync

# Run tools through uv
uv run pytest
uv run ruff check src tests
uv run mypy
```

Optional: `uv run alembic upgrade head` once Postgres is up (green schema stub only).

## License

Apache License 2.0. See [LICENSE](LICENSE).
