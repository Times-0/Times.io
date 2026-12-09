# Kafka / NATS-style event bus stubs

**Status:** deferred pipeline stubs (not live brokers)  
**Date:** 2026-12-08 (America/Los_Angeles)  
**Constraint:** Apache-2.0 clean-room — no Kafka/NATS clients, brokers, or credentials.

## Why stubs (not a live bus)

MVP sync stays on **Redis pub/sub + Postgres NOTIFY** (`SyncDispatcher`, `SYNC_MODE`). A durable **Kafka / NATS** (or similar) bus is parked for multi-world fan-out or an ops event log ([deferred-pipeline.md](https://github.com/Times-0/Times.io) item #1).

Times.io freezes that boundary as typed ports + an in-memory adapter so a real client can swap in without rewriting publishers.

## Stub API — `timesio.domain.event_bus`

| Type | Role |
|------|------|
| `EventBusPort` | Port: `publish` / `subscribe` / `drain` |
| `MemoryEventBus` | Process-local log + topic fan-out (`EventBusBackend.MEMORY` only) |
| `EventEnvelope` | Pydantic Kafka/NATS-shaped envelope (id, topic, key, payload, headers, schema) |
| `make_envelope` / `new_event_id` | Helpers for frozen envelopes |
| `EventBusMatchmakingAdapter` | Thin `MatchmakingBusPort` over `EventBusPort` |
| Enums | `EventBusBackend`, `EventBusTopic` |

### Topics

| `EventBusTopic` | Notes |
|-----------------|-------|
| `timesio.sync.invalidate` | Future catalog / player invalidate fan-out |
| `timesio.world.fanout` | Cross-world ops / population signals |
| `matchmaking.tickets` | Same string as `MatchmakingBusTopic.TICKETS` |
| `matchmaking.assignments` | Same string as `MatchmakingBusTopic.ASSIGNMENTS` |

### Matchmaking bridge

`MatchmakingBridge` still defaults to `MemoryMatchmakingBus`. To route matchmaking through the deferred bus:

```python
bus = MemoryEventBus()
bridge = MatchmakingBridge(bus=EventBusMatchmakingAdapter(bus=bus))
```

`WorldEngine.event_bus` defaults to `MemoryEventBus` (discoverable seat); matchmaking stays on the thin in-process bus unless you inject the adapter.

## Explicit non-goals

- No `aiokafka`, `nats-py`, broker URLs, or credentials.
- No change to `SYNC_MODE` defaults or Redis/NOTIFY MVP path.
- No GPL Timeline source.

## Swap path (later)

1. Keep `EventBusPort` / `EventEnvelope` signatures.
2. Replace `MemoryEventBus` with a Kafka or NATS adapter (`EventBusBackend.KAFKA` / `NATS`).
3. Optionally point `MatchmakingBridge.bus` at `EventBusMatchmakingAdapter`.
4. Optionally mirror `SyncDispatcher` publishers onto `EventBusTopic.SYNC_INVALIDATE` when fan-out outgrows Redis/NOTIFY.

MVP LISTEN/NOTIFY for `SyncDispatcher` is wired — see [sync-listen-notify.md](./sync-listen-notify.md).

## Tests

- `tests/unit/test_event_bus.py`
- `tests/unit/test_event_bus_matchmaking.py`

## References

- Project deferred queue: Kafka / NATS (#1)
- `domain/matchmaking.py` — thin `MatchmakingBusPort` from #45
- `sync/SyncDispatcher` — MVP invalidate path
