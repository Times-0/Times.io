# Times.io

Clean-room **Apache-2.0** Club Penguin Private Server world, built for **Python 3.12+** (3.14 when available) with **asyncio**.

This repository does **not** copy Timeline (GPL-3.0) source. Timeline is treated as a **behavior oracle** (wire opcodes, error codes, UX invariants) only. Implementation follows the Times.io system redesign: Postgres as system of record, Redis as first-class hot plane, and a shared domain kernel with thin AS2/AS3 adapters.

## Status

Pre-alpha scaffold. Current focus: **world + room foundations** (join/leave, capacity, broadcast interest, disconnect cleanup), plus login/world TCP NUL framing and packet codec stubs. Chat and match/waddle are stubs for later.

## Stack

| Layer | Choice |
|-------|--------|
| Runtime | asyncio |
| Models / settings | Pydantic v2 + pydantic-settings |
| ORM | SQLAlchemy 2.0 async + asyncpg |
| Migrations | Alembic |
| Redis | redis.asyncio |
| Passwords | Argon2id (`argon2-cffi`) |
| Logging | structlog |
| Tests | pytest + pytest-asyncio |

## Layout

```text
src/timesio/
  gateway/      # login + world TCP (NUL framing)
  protocol/     # XT/XML codec stubs, adapters
  domain/       # world + room engines (priority)
  sync/         # SYNC_MODE dispatcher (stub)
  infra/        # Postgres / Redis config interfaces
  content/      # crumbs loaders (stub)
  moderation/   # rules + LLM port (stub)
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
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check src tests
mypy
```

Optional: `alembic upgrade head` once Postgres is up (green schema stub only).

## License

Apache License 2.0. See [LICENSE](LICENSE).
