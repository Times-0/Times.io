# Auth and confirm-token design (clarity bar)

**Status:** locked for auth / profile SoR slice (2026-12-07 PT).  
Canonical project-store copy:
`/cursor/stores/bc-dd463132-14d5-4ace-849f-322ace37b4ad/docs/auth-and-confirm-design.md`.

## Goals

Replace stub `LOGIN_FAIL` and fabricated `j#js` nicknames with:

1. **Login gateway** — Argon2id credential verify against Postgres `penguins`, ban gate, mint one-shot Redis confirm, return typed `l` success.
2. **World `j#js`** — consume Redis confirm, load `PlayerRuntime` from `penguin_profiles` (+ membership), attach with ban gate.

Same clarity bar as packet routing / errors: enums, typed errors, Pydantic boundaries, no magic strings.

## Layering

```text
Login XML (LoginRequest)
  → AuthService.authenticate
      → PasswordHasher.verify (Argon2id)
      → active BanRecord?
      → WorldDirectory.list_endpoints
      → PresenceService.mint_confirm
  → LoginSuccessPacket (l) | WireError

World j#js (JoinServerBody)
  → PresenceService.consume_confirm → Capability | None
  → PlayerLoader.load_runtime
  → PlayerLoader.active_ban
  → WorldEngine.attach_session(..., active_ban=)
  → join_server spine
```

## Enums / typed failures

| Type | Role |
|------|------|
| `AuthFailureKind` | `invalid_credentials` / `arena_denied` (map → `WireError.LOGIN_FAIL`) |
| `RedisKeyPrefix` | `conf` / `online` / `users` (no bare key-prefix strings in services) |
| `LoginArena` | Allowed XML login `z` values (`w1` default) |
| Existing `BanReasonCode` / `BanActiveError` | Ban gate on login + attach |
| Existing `Capability` | Stored with confirm; used when building `PlayerRuntime` |

## Passwords

- **Argon2id** via `argon2-cffi` (`PasswordHasher` OOP wrapper).
- Stored only as `penguins.password_hash`.
- **No MD5** and no MD5→Argon2 upgrade path (locked prefs).
- Login XML `pword` is verified as the password secret against Argon2id (rndK remains protocol-compatible noise for Flash handshake; it is **not** mixed into the Argon2 verify).

## Confirm bridge (Redis)

| Key | Value | TTL |
|-----|-------|-----|
| `conf:{penguinId}` | `{token}:{capability}` | ~15m (`confirm_ttl_seconds`) |

- Minted on successful login; **single-use** delete on world consume.
- Client receives bare `token` in `LoginSuccessPacket`; world `j#js` sends that token back.
- Replay / missing / mismatch → `WireError.LOGIN_FAIL`.

## Profile-backed `PlayerRuntime`

`PlayerLoader` reads 3NF tables (not a wide `penguins` row):

- Identity: `penguins.id`
- Display / outfit / mod: `penguin_profiles`
- Membership: active `memberships` window → `is_member` / `member_days`
- Capability: from confirm payload (login sniff of nick `|` ⇒ AS3, else AS2; mono modes force)

Missing profile → `LOGIN_FAIL` (do not fabricate `p{id}`).

## Login success wire (`l`)

OOP `LoginSuccessPacket` — no domain f-strings.

- **AS2:** `%xt%l%-1%<id>%<confirm>%<friends>%<world_bars>%`
- **AS3:** `%xt%l%-1%<id>\|<swid>%<confirm>%<login_key>%<world_bars>%<email>%`

`world_bars`: `|`-joined `WorldEndpoint.bar_token()` values
`id,name,host,port,population` (host:port from settings / `worlds` registry — Redis population when present).

## Ports (testability)

- `PasswordHasher` — real Argon2id; tests use real hasher (fast params OK in unit tests).
- `AuthService` — takes `PostgresPort` + `PresenceService` + `WorldDirectory` + optional login `RateLimiter`.
- `PlayerLoader` — takes `PostgresPort`.
- Unit tests use in-memory fakes / session stubs; live infra remains `TIMESIO_LIVE_INFRA=1`.

## Login rate limits (Redis)

- Key: `rl:login:{username}` via `RedisKeyPrefix.LOGIN_RATE` + shared `RateLimiter`.
- Default algorithm: **token bucket**; default fail policy: **fail-closed** (Redis errors deny login — prefer brute-force protection over availability).
- Chat uses **fail-open** for the same Redis infra errors (see `timesio.infra.rate_limit`); that choice is deliberate and surface-specific.
- Exceeded limit → `AuthFailureKind.RATE_LIMITED` → wire `LOGIN_FAIL` (101).

## Non-goals

- Chat / activation-hash `;` UX / WebAuthn
- Live Firebase credentials / product `$fire` session minting (typed stubs only — see [friends-cp-firebase-stubs.md](./friends-cp-firebase-stubs.md))
- Postgres content catalogs (secondary core)
- Jump-line confirm (`q#sj`) — done; same Redis confirm helpers (`PresenceService.mint_confirm`)
