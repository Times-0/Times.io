# SyncDispatcher Postgres LISTEN/NOTIFY

**Status:** wired for `SYNC_MODE=db_listen|both`  
**Date:** 2026-12-08 (America/Los_Angeles)

## Modes

| `SYNC_MODE` | Behavior |
|-------------|----------|
| `db_listen` (**default**) | World attaches an asyncpg LISTEN bridge; invalidates publish via `pg_notify`. External SQL/admin writers reach online clients without Refresh polling. |
| `events` | In-process domain invalidate only. Raw SQL alone will not push; use Admin API / service publishers. |
| `both` | Events for instant in-app path + LISTEN/NOTIFY for external writers. Handler fan-out dedupes identical `(channel, payload)` pairs inside a short window. |

Tradeoffs match [timesio-system-redesign §7](https://github.com/Times-0/Times.io) (Project store copy): prefer `db_listen` by default; enable `both` when multi-writer ops tools exist.

## Transport

| Piece | Role |
|-------|------|
| `PostgresSyncListenBridge` | Dedicated non-pooled asyncpg LISTEN connection + `pg_notify` publish |
| `MemorySyncListenBridge` | In-process stand-in for unit tests (no Postgres) |
| Envelope channel `timesio_sync` | JSON `{"channel","payload"}` — primary app publish path |
| Per-channel aliases `timesio_<sync_channel>` | LISTEN for bare SQL `NOTIFY` writers (`coins_changed`, `catalog.places` → `timesio_catalog_places`, …) |

Payloads stay small (entity id / reason). Do **not** stuff full rows into NOTIFY.

## Boot wiring

- `WorldGateway` attaches `PostgresSyncListenBridge` from `Settings.postgres_dsn` when `uses_db_listen` and no bridge was injected.
- `hydrate_catalogs` / `close` start and stop the dispatcher (LISTEN lifecycle).
- Standalone Admin with a real `PostgresPort` gets a notify-capable dispatcher so `/v1/catalog/invalidate` crosses process boundaries via NOTIFY.

Without a bridge, `notify_db_change` remains an in-process simulation so existing unit tests need no database.

## Explicit non-goals

- No per-player Refresh polling.
- No Kafka/NATS (see `docs/event-bus-stubs.md`).
- No Redis pub/sub for MVP sync (events stay in-process; Redis remains presence/registry/rate-limits).

## Tests

- `tests/unit/test_sync.py` — mode matrix, memory bridge, dedupe
- `tests/unit/test_sync_pg_listen.py` — channel helpers / envelope codec
- `tests/integration/test_sync_listen_notify.py` — live Postgres LISTEN/NOTIFY (CI + `TIMESIO_LIVE_INFRA`)
