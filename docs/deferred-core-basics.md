# Deferred core basics

**Status:** Primary audited surface done with tests (Phase A–B + auth/profile SoR + OOP/AS2–AS3 COMPLETE blockers).  
Canonical project-store copy:
`/cursor/stores/bc-dd463132-14d5-4ace-849f-322ace37b4ad/docs/deferred-core-basics.md`.

## Closed (TI-12 / PR #4)

Login XML, protocol validation, presence seams, settings/admin, gateway phases, category handler routing — see store doc for the full closed list.

## Closed (Phase A — clarity bar + 3NF)

- Design docs: `docs/errors-and-bans-design.md`, `docs/schema-3nf-design.md`
- Ban/moderation/ledger enums; `BanActiveError` / `InsufficientFundsError`; `BanRecord`
- 3NF tables + Alembic `20261208_0003_schema_3nf_core`
- `ErrorPacket` accepts `WireError`

## Closed (Phase B — world/room vertical slice)

- Movement / emotes / snowball handlers + room broadcast via category routers
- Ban attach gate (`BanRecord` → 601/602 on `attach_session`)

## Closed (Auth / profile SoR)

- Design: `docs/auth-and-confirm-design.md`
- Argon2id `PasswordHasher` + `AuthService` (arena enum, typed `AuthError`)
- Redis confirm mint/consume with capability payload (`PresenceService`)
- `LoginSuccessPacket` (`l`) + real login gateway path (no stub `LOGIN_FAIL`)
- Profile-backed `PlayerLoader` → `PlayerRuntime` on `j#js` (no fabricated `p{id}`)
- Enums: `AuthFailureKind`, `LoginArena`, `RedisKeyPrefix`

## Closed (Primary OOP + AS2/AS3 test COMPLETE blockers)

- Adapter + mono `ClientMode` + dual-capability room/`lp` tests
- `EconomyService`, `SyncDispatcher` OOP lifecycle, `WorldCatalog` port
- `JoinServerPacket.moderator: ModeratorLevel`; typed `DualXtPacket` enums

## Closed (Secondary catalogs — seed + hydrate + live remount)

- Crumb `ContentPack` DTOs (rooms/items/floors/furniture/igloo/puffle/stamps)
- `CatalogSeedService` / `CatalogHydrateService` / `ContentCatalogService`
- `MemoryCatalogRepository` + `PostgresCatalogRepository` (upsert/list)
- WorldEngine `hydrate_places` + world gateway boot hydrate when place rows exist
- Sync invalidate via `SyncChannel.CATALOG_*` (places/items/floors/furniture/igloo/puffle/stamps + ALL)
- Live invalidate → remount: `ContentCatalogService.bind_world` + merge places while players attached
- Unit coverage: `tests/unit/test_catalog_seed_hydrate.py`, `tests/unit/test_postgres_catalog_repository.py`

## Closed (Chat + moderation)

- Typed ``MessageAction`` / ``m#sm`` handler + ``SendMessagePacket``
- ``ChatService`` pipeline (escape, ``!`` command fork, mute/stealth/mascot gates)
- Rules + optional httpx LLM port with **timeout fail-open**
- Room broadcast + rate limiter (memory / Redis ``rl:chat``)
- Unit coverage: ``tests/unit/test_chat*.py``

## Closed (Redis rate limits — login / chat / admin)

- Shared typed ``RateLimiter`` (``sliding_window`` | ``token_bucket``) over ``redis.asyncio`` / ``FakeRedis``
- Policy enums: ``RateLimitSurface``, ``RateLimitAlgorithm``, ``RateLimitFailPolicy``
- Fail-closed login/admin; fail-open chat (infra errors) — documented in ``timesio.infra.rate_limit``
- Keys: ``rl:login`` / ``rl:chat`` / ``rl:admin``; wired in ``AuthService``, ``build_chat_service``, ``create_admin_app``
- Unit coverage: ``tests/unit/test_rate_limit.py`` (+ auth / chat / admin adapters)

## Remaining gaps (not primary core basics)

| Gap | Track |
|-----|-------|
| Inventory / friends / igloo / stamps **handlers** | Tables/models present; feature services later |
| Timeline→Times.io data migration script | **Partial** — `penguins` + inventory/assets/igloo/friendships mappers; see [timeline-migration.md](./timeline-migration.md) |
| Jump-line confirm (`q#sj`) | **Done** — `handlers/jump/` + Redis `mint_confirm` |
| Live LISTEN/NOTIFY wiring (dispatcher already OOP) | **Done** — `sync/pg_listen.py` + `docs/sync-listen-notify.md` |

Feature-gated opcodes beyond the world+room spine stay in `docs/deferred-pipeline.md`.
