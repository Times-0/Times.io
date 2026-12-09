# Times.io schema architecture (full green 3NF)

**Status:** locked layout for core + secondary catalogs + known later domains (2026-12-07 PT)  
**Constraint:** SQLAlchemy async ORM + Alembic; **3NF**; named enums (no magic strings); **not** a Timeline MySQL/`*line` clone.  
**Companions:** [`schema-3nf-design.md`](./schema-3nf-design.md) (Phase A core detail), [`errors-and-bans-design.md`](./errors-and-bans-design.md)

Phase A already landed identity / economy / bans / worlds. This document expands the **full Postgres surface** so catalogs and known later domains have intentional tables before bulk feature code. Services and handlers may stay stubs; tables and models should not.

---

## 1. Store boundaries

| Concern | Store | Why |
|---------|-------|-----|
| Accounts, profiles, memberships, bans | **Postgres** | ACID SoR |
| Coin ledger + balance cache | **Postgres** | Audit + reconcile |
| Content catalogs (places, items, floors, furniture, igloo types, puffle types, stamps) | **Postgres** | Secondary core — not forever code-seeded; crumbs **seed/import** |
| Ownership (inventory, stamp book, owned furniture/floors/igloos) | **Postgres** | Player durable state |
| Friends edges (minimal) | **Postgres** | Relational graph; presence online flags stay Redis |
| Igloo home config + placements; owned puffles | **Postgres** | Placeholders ready for igloo/puffle features |
| Moderation notes | **Postgres** | Staff audit trail beside `bans` |
| Ninja rank progress | **Postgres** | 1:1 durable progress (AS3 player-string field) |
| World registry rows | **Postgres** | Durable host:port/capacity; live population Redis |
| Room occupancy / broadcast interest | **World memory** | Latency |
| Live `internal_id` room instances | **World memory** | `ext_id` is catalog; allocate distinct `internal_id` only for a second live instance |
| Online / place / playing / confirm / jump tokens / population / rate limits | **Redis** | TTL + cross-process |
| Crumb JSON packs | **Files / admin payloads** | Boot seed + Pydantic DTOs; **not** occupancy SoR |

**Redis key families** stay on `RedisKeyPrefix` (`conf`, `online`, `users`). Do not mirror full inventories into Redis except short TTL join caches invalidated on write.

---

## 2. Normalization goals

Practical 3NF: one theme per table; non-key attributes depend on the key, the whole key, and nothing but the key.

| Theme | Table(s) |
|-------|----------|
| Identity / auth | `penguins` |
| Display / outfit / staff | `penguin_profiles` |
| Membership windows | `memberships` |
| Ban events | `bans` |
| Staff free-text notes | `moderation_notes` |
| Coin cache / ledger | `coin_balances`, `coin_ledger` |
| World registry | `worlds` |
| Place catalog | `places` |
| Item catalog | `items` |
| Floor / furniture / igloo-type / puffle-type catalogs | `floors`, `furniture_types`, `igloo_types`, `puffle_types` |
| Stamp taxonomy | `stamp_categories`, `stamps` |
| Clothing/item ownership | `inventory` |
| Catalog ownership (igloo assets) | `owned_floors`, `owned_furniture`, `owned_igloo_types` |
| Stamp book | `penguin_stamps` |
| Stamp-book cover | `stamp_book_covers`, `stamp_book_cover_stamps`, `stamp_book_cover_items` |
| Friends | `friendships` |
| Active igloo + furniture layout | `igloo_homes`, `igloo_placements` |
| Owned puffle instances | `puffles` |
| Card-Jitsu progress | `ninja_progress` |

Equipped outfit slots remain on `penguin_profiles` (current outfit, not ownership history). Inventory rows are ownership; profile slots reference item ids currently worn.

---

## 3. Core tables (Phase A — unchanged themes)

See [`schema-3nf-design.md`](./schema-3nf-design.md) for column-level Phase A detail.

| Table | PK | Notes |
|-------|-----|-------|
| `penguins` | `id` | username, password_hash, swid, email, created_at |
| `penguin_profiles` | `penguin_id` → penguins | nickname, language, outfit slots, moderator |
| `memberships` | `id` | starts_at / ends_at windows |
| `bans` | `id` | `BanReasonCode`; `issued_by_id` nullable |
| `coin_balances` | `penguin_id` | cache; ledger is SoR |
| `coin_ledger` | `id` | `CoinLedgerReason` via `reason_code` |
| `worlds` | `id` (text) | name, host, port, capacity |

---

## 4. Content catalogs

Catalog PKs match **client/crumb ids** (int) so ownership FKs and wire item ids align. Crumbs remain the import format; Postgres is the durable editable SoR once seeded.

### 4.1 `places`

| Column | Type | Notes |
|--------|------|-------|
| `ext_id` | int PK | Catalog / client room id |
| `name` | varchar(64) | |
| `kind_code` | varchar(32) | `RoomKind` value |
| `max_users` | int | |
| `member_only` | bool | |
| `required_item_id` | int null FK → `items.id` | Gate item |
| `is_active` | bool | Soft hide without delete |
| `updated_at` | timestamptz | |

**Not stored:** live `internal_id`, occupants, coordinates of players.

### 4.2 `items`

| Column | Type | Notes |
|--------|------|-------|
| `id` | int PK | Client item id |
| `name` | varchar(64) | |
| `kind_code` | varchar(32) | `ItemKind` |
| `cost` | int ≥ 0 | Shop price; 0 = free/award |
| `member_only` | bool | |
| `is_active` | bool | |
| `updated_at` | timestamptz | |

### 4.3 `floors` / `furniture_types` / `igloo_types` / `puffle_types`

Same catalog shape: `id` PK, `name`, `cost`, `member_only`, `is_active`, `updated_at`.  
`furniture_types` adds optional `max_quantity` (per-home cap hint).  
`puffle_types` adds optional `max_health` default for new instances.

### 4.4 `stamp_categories` + `stamps`

| `stamp_categories` | `id` PK, `name`, `sort_order` |
| `stamps` | `id` PK, `category_id` FK, `name`, `description` null, `difficulty_code` (`StampDifficulty`), `is_active` |

---

## 5. Ownership and player durable state

### 5.1 `inventory`

| Column | Type | Notes |
|--------|------|-------|
| `penguin_id` | FK | composite PK |
| `item_id` | FK → items | composite PK |
| `acquired_at` | timestamptz | |

One row per owned clothing/award item (CP inventory is a set).

### 5.2 `owned_floors` / `owned_furniture` / `owned_igloo_types`

| Pattern | PK | Extra |
|---------|-----|-------|
| `owned_floors` | (penguin_id, floor_id) | acquired_at |
| `owned_furniture` | (penguin_id, furniture_type_id) | `quantity` ≥ 1, acquired_at |
| `owned_igloo_types` | (penguin_id, igloo_type_id) | acquired_at |

### 5.3 `penguin_stamps`

`(penguin_id, stamp_id)` PK + `earned_at` + `is_recent`.

### 5.3b Stamp-book cover

**`stamp_book_covers`** (1:1 theme):

| Column | Notes |
|--------|-------|
| `penguin_id` PK/FK | |
| `color` / `highlight` / `pattern` / `icon` | client art ids (Houdini ranges) |
| `updated_at` | |

**`stamp_book_cover_stamps`**: `(penguin_id, stamp_id)` PK + `x`/`y`/`rotation`/`depth`.  
**`stamp_book_cover_items`**: `(penguin_id, item_id)` PK + geometry; FLAG vs AWARD from `items.kind_code` at encode time.

### 5.4 `friendships` (minimal relational)

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `penguin_id` | FK | owner side of the edge |
| `friend_id` | FK → penguins | other penguin |
| `status_code` | varchar(32) | `FriendshipStatus` |
| `created_at` | timestamptz | |
| `updated_at` | timestamptz | |

Unique `(penguin_id, friend_id)`. Check `penguin_id <> friend_id`.  
Online/offline for friends UI stays **Redis** presence — this table is durable graph only. Friends-cp plane remains deferred.

### 5.5 Igloo placeholders

**`igloo_homes`** (1:1 active home config):

| Column | Notes |
|--------|-------|
| `penguin_id` PK/FK | |
| `igloo_type_id` FK → igloo_types | |
| `floor_id` FK → floors null | |
| `music_id` int null | client music id; no catalog table yet |
| `privacy_code` | `IglooPrivacy` |
| `updated_at` | |

**`igloo_placements`**:

| Column | Notes |
|--------|-------|
| `id` bigserial | |
| `penguin_id` FK → igloo_homes | |
| `furniture_type_id` FK | |
| `x`, `y`, `rotation`, `frame` | layout ints |
| `created_at` | |

### 5.6 `puffles` (owned instances)

| Column | Notes |
|--------|-------|
| `id` bigserial | instance id (wire walking id) |
| `penguin_id` FK | |
| `puffle_type_id` FK | |
| `name` varchar(16) | |
| `health`, `hunger`, `rest` | ints; care meters |
| `walked` bool | currently walking |
| `backyard` bool | parked in backyard vs igloo |
| `hat` int | equipped puffle hat care-item id (0 = none) |
| `has_dug` bool | has completed at least one dig |
| `adopted_at` | |

### 5.7 `ninja_progress`

| Column | Notes |
|--------|-------|
| `penguin_id` PK/FK | |
| `rank` | int (card-jitsu belt rank) |
| `progress` | int | optional XP-ish |
| `updated_at` | |

### 5.8 `moderation_notes`

| Column | Notes |
|--------|-------|
| `id` bigserial | |
| `penguin_id` FK | subject |
| `author_id` FK null | staff penguin |
| `kind_code` | `ModerationNoteKind` |
| `body` text | |
| `created_at` | |

Complements `bans` / `ModerationAction` enums; not a substitute for ban rows.

---

## 6. FK graph

```text
penguins ──1:1── penguin_profiles
    │        └──1:1── coin_balances
    │        └──1:1── ninja_progress
    │        └──1:1── igloo_homes ──► igloo_types
    │              │              └──► floors (nullable)
    │              └──1:N── igloo_placements ──► furniture_types
    ├──1:N── coin_ledger
    ├──1:N── memberships
    ├──1:N── bans (issued_by_id ──► penguins)
    ├──1:N── moderation_notes (author_id ──► penguins)
    ├──1:N── inventory ──► items
    ├──1:N── owned_floors ──► floors
    ├──1:N── owned_furniture ──► furniture_types
    ├──1:N── owned_igloo_types ──► igloo_types
    ├──1:N── penguin_stamps ──► stamps
    ├──1:1── stamp_book_covers
    ├──1:N── stamp_book_cover_stamps ──► stamps
    ├──1:N── stamp_book_cover_items ──► items
    ├──1:N── friendships (friend_id ──► penguins)
    └──1:N── puffles ──► puffle_types

stamp_categories ──1:N── stamps
places.required_item_id ──► items
worlds (standalone registry)
```

---

## 7. Enum vocabulary (Postgres stores string/int codes)

| Enum | Used on |
|------|---------|
| `RoomKind` | `places.kind_code` |
| `ItemKind` | `items.kind_code` |
| `StampDifficulty` | `stamps.difficulty_code` |
| `FriendshipStatus` | `friendships.status_code` |
| `IglooPrivacy` | `igloo_homes.privacy_code` |
| `ModerationNoteKind` | `moderation_notes.kind_code` |
| `BanReasonCode` / `CoinLedgerReason` / `ModeratorLevel` | existing core |

ORM maps codes as `String`/`Integer` with enum-valued properties (same pattern as `Ban.reason_code`) — clarity bar without Postgres `ENUM` type churn.

---

## 8. Alembic plan

| Revision | Role |
|----------|------|
| `20261207_0001` | Stub penguins + coin_ledger |
| `20261208_0002` | worlds + penguin core columns |
| `20261208_0003` | 3NF core split |
| **`20261208_0004_full_schema_catalogs`** | Create all catalog + ownership + placeholder tables above |

Fresh installs: `alembic upgrade head`. No Timeline dump import here.

---

## 9. Runtime wiring notes

- **`WorldDirectory` + `WorldCatalog`:** login uses a catalog port (`SettingsWorldCatalog` / `MemoryWorldCatalog` / `PostgresWorldCatalog`). Prefer `PostgresWorldCatalog` (`SELECT` from `worlds`) when a session is available and rows exist; otherwise fall back to settings. Population still from Redis (matched by `presence.world_id`).
- **Room engine:** consumes `RoomDefinition` DTOs. `ContentCatalogService` seeds crumbs (`ContentPack`) into catalog tables and hydrates active `places` → `RoomDefinition` (preferred crumb `internal_id`, else `internal_id == ext_id`). Occupancy never hits Postgres.
- **Catalog sync:** admin/DB changes push via `SyncDispatcher` + `SyncChannel.CATALOG_*` (events / `db_listen`) — not Refresh polling. World gateway `bind_world`s the live `WorldEngine`; place invalidate reloads the snapshot **and** remounts rooms (empty world replaces; occupied world merges definitions in place without kicking occupants).
- **Inventory / stamps / friends / igloo / puffle ownership:** models + migrations only until those feature tracks start — catalog seed/hydrate covers type tables; no chat/game handlers in this slice.

---

## 10. Explicit non-goals (this slice)

- Timeline schema compatibility or `*line` naming
- Chat message history tables (chat is ephemeral + LLM moderation; revisit if product needs logs)
- Match/waddle durable tables (match state is in-memory for MVP)
- Mail / postcard tables (park with deferred pipeline)
- Sharding / partitioning
- Replacing Redis presence with SQL
- Implementing inventory/igloo/puffle/friends handlers

---

## 11. Test bar (done-bar)

- Every designed Postgres table is registered on `Base.metadata`.
- FK targets asserted for new ownership/catalog edges.
- Demoted Phase A columns remain absent from `penguins`.
- `WorldDirectory` / catalog unit coverage: settings + memory catalogs; Postgres catalog DB rows + empty fallback.

---

## References

- Preferences: schema up-front lock, Postgres SoR, Redis hot path, 3NF, done-bar
- System redesign §6 Persistence
- Phase A detail: [`schema-3nf-design.md`](./schema-3nf-design.md)
- Deferred catalogs track: [`deferred-core-basics.md`](./deferred-core-basics.md)
