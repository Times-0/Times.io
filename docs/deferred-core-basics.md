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

## Remaining gaps (not primary core basics)

| Gap | Track |
|-----|-------|
| **Postgres SoR content catalogs** (room crumbs, items, floors, …) | Schema/ORM/Alembic laid out in `docs/schema-architecture.md` + `20261208_0004`; **seed/loaders + runtime hydrate** still secondary |
| Chat handlers + moderation LLM port | After world+room (build priority) |
| Inventory / friends / igloo / stamps **handlers** | Tables/models present; feature services later |
| Timeline→Times.io data migration script | Separate, later |
| Jump-line confirm (`q#sj`) | Later; reuse Redis confirm helpers |
| Postgres-backed economy/world catalog + LISTEN/NOTIFY | Infra polish after catalogs schema |

Feature-gated opcodes beyond the world+room spine stay in `docs/deferred-pipeline.md`.
