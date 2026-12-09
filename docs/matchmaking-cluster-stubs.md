# Separate matchmaking cluster stubs

**Status:** deferred pipeline stubs (not a live cluster)  
**Date:** 2026-12-08 (America/Los_Angeles)  
**Constraint:** Apache-2.0 clean-room — no GPL Timeline matchmaking, no Kafka/NATS dependency.

## Why stubs (not extracted cluster)

MVP keeps **in-world** match lifecycle on `MatchService` (waddle / table XT: `z#jw` / `lw` / `gw`, `w#jx`, …). A **separate matchmaking cluster** is parked for horizontal match load or cross-world lobbies ([deferred-pipeline.md](https://github.com/Times-0/Times.io) item #2).

Times.io freezes that boundary as typed ports + in-memory adapters so a real cluster client (or Redis-backed queue) can swap in without rewriting waddle handlers.

## Stub API

### Cluster + bus — `timesio.domain.matchmaking`

| Type | Role |
|------|------|
| `MatchmakingCluster` | Port: enqueue / cancel / list / `try_form_matches` / drain events |
| `MemoryMatchmaker` | Process-local FIFO keyed by `(kind, rules_key, seat_count)` |
| `MatchmakingBusPort` / `MemoryMatchmakingBus` | Thin pub/sub for ticket + assignment signals (not Kafka/NATS) |
| `MatchmakingEnqueueRequest` / `MatchmakingTicket` | Pydantic enqueue + ticket DTOs |
| `MatchPartyMember` / `MatchAssignment` | Formed party → host-world handoff |
| `MatchmakingEvent` / `MatchmakingBusMessage` | Cluster events + bus envelope |
| `MatchmakingBridge` | Façade: cluster + bus + optional local `MatchService` |
| Enums | `MatchmakingTicketStatus`, `MatchmakingEventKind`, `MatchmakingBusTopic` |

### Bridge ↔ MatchService

- XT handlers stay on `MatchService`.
- `MatchmakingBridge.enqueue_local` / `form_and_publish` drive the deferred queue.
- `apply_assignment` registers a `WaddleDefinition` on the **host** world's `MatchService` when `host_world_id` matches (does not seat remote sessions).
- `local_lobby_snapshot` projects in-world lobbies for debug / future sync (`MatchService.iter_matches`).

`WorldEngine.matchmaking` defaults to this bridge (bound to `WorldEngine.matches` + `world_id`).

## Explicit non-goals

- No Kafka, NATS, or durable event log in this PR.
- No cross-world jump/confirm seating automation.
- No change to classic waddle XT wire contracts.
- No GPL Timeline source.

## Swap path (later)

1. Keep `MatchmakingCluster` / `MatchmakingBusPort` signatures.
2. Replace `MemoryMatchmaker` with an HTTP/gRPC cluster client.
3. Replace `MemoryMatchmakingBus` with Redis pub/sub, or route through `EventBusMatchmakingAdapter` + `EventBusPort` (see [event-bus-stubs.md](./event-bus-stubs.md)).
4. Host worlds subscribe to `matchmaking.assignments` and call `apply_assignment`.

## Tests

- `tests/unit/test_matchmaking_cluster.py`
- `tests/unit/test_matchmaking_bridge.py`

## References

- Project deferred queue: separate matchmaking cluster (#2)
- `domain/match.py` — in-world MatchService / waddle engine
- Friends-cp / Firebase stubs — same ports + memory pattern
