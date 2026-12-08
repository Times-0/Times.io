# Deferred core basics

**Status: complete (TI-12)** — items below were closed in the core-basics PR. Feature-gated outbound opcodes (sp / emote / chat / gtc / …) live in the product backlog when those features land, not here.

## Closed

### Login gateway XML path
- Typed XML request bodies (`VerChkRequest`, `RndKRequest`, `LoginRequest`) + OOP XML responses
- Shared `Gateway` base; login uses typed verChk version parse (not stringly substring checks)
- Credential / confirm-token path remains **intentionally stubbed** (`LOGIN_FAIL`) until auth work

### Protocol completeness
- Inbound XT/XML validation → `ProtocolFault` TE00x-class disconnect
- Router capability filters raise `FeatureNotAvailable`
- AS2/AS3 `sniff_capability` (nick `|` ⇒ AS3); igloo quirks stay with igloo features
- Pre-`j#js` phase whitelist / ignorable XT (`PRE_JS_HANDLED` / `PRE_JS_IGNORABLE`)

### Session / presence seams
- `Connection` with bounded outbound queue (backpressure)
- Redis presence hooked on world attach / disconnect (`users:{worldId}` + online lock)
- Population reconcile via `PresenceService.reconcile_population` / `WorldEngine.reconcile_presence`

### Error / enum taxonomy
- Expanded wire codes (401 / 601 / 602 + existing)
- Typed domain exceptions (`TimesioError`, `DomainError`, `ProtocolError`, `FeatureNotAvailable`, …)
- XML builders as OOP models in `protocol/xml_messages.py` (codec `build_*` thin wrappers)

### Infra / settings
- Structured `AsyncPostgresDsn` / `RedisUrl` annotated settings types
- Minimal Admin FastAPI (`/health`, `/v1/penguins/{id}`)
- Alembic `20261208_0002` worlds table + penguin language/color/banned_until
- Live Redis/Postgres integration smokes (`TIMESIO_LIVE_INFRA=1`; enabled in CI services)

### Gateway ↔ domain
- Shared `Gateway` base for login + world
- Phase machine: `WORLD_PRE_JS` → XT enable on `j#js` (`Session.enable_xt` / `xt_enabled`)

### Handler routing (locked design)
- Category routers (`handlers/join`, `handlers/user`) with `XtCategory` / `JoinAction` / `UserAction`
- Default phases on router; `@router.on(JoinAction.…)` ; raw string escape; optional class handlers via `add_handler`
- Manual `include_router` in `build_world_router()` — no auto-discovery
- See `docs/handler-routing-design.md`
