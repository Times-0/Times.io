# Times.io deferred / later-todo pipeline

**Status:** parked intentionally — not forgotten  
**Audited:** 2026-12-08 (America/Los_Angeles) against `Times-0/Times.io` `main` (plugin registry [#47](https://github.com/Times-0/Times.io/pull/47); plugin config/isolation row **#11** / TI-63 per user direction 2026-12-08)  
**Why separate:** MVP build order is **world + room → chat → multiplayer/waddle**. These items are **explicitly out of MVP** but remain on the roadmap so they do not vanish from planning.

Canonical “not MVP” callouts also live in [timesio-system-redesign.md](./timesio-system-redesign.md) §2/§8 and [rewrite-decisions.md](./rewrite-decisions.md).

**Status legend**

| Status | Meaning |
|--------|---------|
| **done** | Landed on `main`; revisit only for gaps |
| **stubbed** | Typed ports / XT surface / memory adapters on `main`; no live product/infra yet |
| **partial** | Meaningful handlers landed; named remainder still open |
| **open** | Not started beyond design mentions |

---

## Later-todo queue (ordered for revisit after core vertical slice)

| # | Item | Status | Origin / note | Revisit when |
|---|------|--------|---------------|--------------|
| 1 | **Kafka / NATS (or other bus)** | **stubbed** | [#46](https://github.com/Times-0/Times.io/pull/46): `EventBusPort` / `MemoryEventBus` + `docs/event-bus-stubs.md`. MVP sync stays Redis pub/sub + Postgres NOTIFY (`SyncDispatcher` + [#50](https://github.com/Times-0/Times.io/pull/50) LISTEN/NOTIFY). | Multi-world fan-out outgrows Redis pub/sub, or ops needs durable event log |
| 2 | **Separate matchmaking cluster** | **stubbed** | [#45](https://github.com/Times-0/Times.io/pull/45): `MatchmakingCluster` / `MemoryMatchmaker` + thin bus. In-world `MatchService` remains the live path. | Horizontal match load or cross-world lobbies demand extraction |
| 3 | **Friends-cp / friends social plane** | **stubbed** | Presence spine [#24](https://github.com/Times-0/Times.io/pull/24) + buddy XT [#32](https://github.com/Times-0/Times.io/pull/32) + typed plane [#43](https://github.com/Times-0/Times.io/pull/43): `FriendsCpPlane` / `FriendsPresenceBridge` — no live Disney UI | Full Friends-cp product / JumpLine side-channel after stubs |
| 4 | **Firebase auth / `$fire` path** | **stubbed** | [#43](https://github.com/Times-0/Times.io/pull/43): `StubFirebaseAuth` / `MemoryFirebasePresence` — no credentials; Argon2id remains SoR | Only if product still wants Firebase clients |
| 5 | **EPF** | **partial** | Field-ops / spy-phone XT landed [#29](https://github.com/Times-0/Times.io/pull/29) (`f#epfga`/`epfsa`/`epfgr`/`epfgf`/`epfsf`/`epfai`/`epfgm`/`spy`). Mission entry stubs: System Defender `f#epfgrantreward`, Spy Drills `z#zr`/`z#zc`, medal-stamp `z#epfsf`. **Still open:** real System Defender / Spy Drills / PSA mission engines (overlap with #6b). | After match engines + content crumbs for missions |
| 6 | **Sound Studio / blob assets** | **partial** | XT stubs [#41](https://github.com/Times-0/Times.io/pull/41); blob port + Dance Club timed broadcast foundations (`ObjectStorePort` / `DanceClubBroadcastService`, see [sound-studio-broadcast.md](./sound-studio-broadcast.md)). **Still open:** live S3-compatible adapter; optional SoR blob-key-only patterns; production playlist tuning | When UGC needs a real object bucket or further broadcast polish |
| 6b | **Individual mini-game engines** | **partial** | Shared enter/score/leave XT stubs [#42](https://github.com/Times-0/Times.io/pull/42) + [#52](https://github.com/Times-0/Times.io/pull/52) + [#61](https://github.com/Times-0/Times.io/pull/61) + [#63](https://github.com/Times-0/Times.io/pull/63) + [#65](https://github.com/Times-0/Times.io/pull/65) + [#66](https://github.com/Times-0/Times.io/pull/66) + [#67](https://github.com/Times-0/Times.io/pull/67) + [#69](https://github.com/Times-0/Times.io/pull/69). **Bean Counters** real score/rules/stamps surface (room ``901``, ``BeanCountersRules`` + Houdini-shaped ``zo`` stamp fields; classic Disney stamp group empty — see ``docs/bean-counters-rules.md``). **Puffle Round-Up** real score/rules/stamps surface (room ``902``, ``PuffleRoundUpRules`` + Houdini-shaped ``zo`` stamp fields; classic Disney stamp group empty — see ``docs/puffle-roundup-rules.md``). **Hydro-Hopper** real score/rules/stamps surface (room ``903``, ``HydroHopperRules`` + shared ``GameEndStampInfo`` ``zo`` fields; classic Disney stamp group empty — see ``docs/hydro-hopper-rules.md``). **Ice Fishing** real score/rules/stamps surface (room ``904``, ``IceFishingRules`` + shared ``GameEndStampInfo`` ``zo`` fields; Disney stamp group ``52`` / crumbs 372–390 — see ``docs/ice-fishing-rules.md``). + next pack for **Cart Surfer**, **Jet Pack Adventure**, **Thin Ice**, **Pizzatron 3000**, **Catchin' Waves**, **Aqua Grabber**, **Paint By Letters** books **917–919**, **DJ3K**, **Puffle Launch**, **Smoothie Smash**, **Bits & Bolts**, **Pufflescape**, **Dance Contest**, **System Defender** arcade room. **Astro Barrier** (CP room **900**) stays **unregistered**: stub match arena owns `ext_id` 900 as `MATCH_ARENA`; dual-binding `j#jg`/`z#zo`/`z#lz` onto that place would break arena join — remount after arena remap. **Find Four** `MatchRules` + Coffee Shop `rules_key` binding + **table→active match XT loop** (`a#jt` → `z#jz`/`uz` → `sz` → `z#zm`/`gz` → leave/`zo`). **Mancala** `MatchRules` + Book Room tables `100–104` `rules_key` binding + **table→active match XT loop** (`a#jt` → `z#jz`/`uz` → `sz` `Mancala` → `z#zm`/`gz` → leave/`zo`). **Sled** `MatchRules` stub + Ski Hill tracks `100–103` + **waddle→arena active match XT loop** (`z#jw` fill → `sw` arena `999` → `z#jz`/`uz` → `sz` `Sled` → `z#zm`/`gz` → `zo`/leave/`cz`); **Treasure Hunt** `MatchRules` stub + Cove tables `300–307` + **table→active match XT loop** (`a#jt` → `z#jz`/`uz` → `sz` `TreasureHunt` → `z#zm`/`gz` → leave/`zo`, shared pot). Default town waddle still `StubMatchRules` ([#13](https://github.com/Times-0/Times.io/pull/13)/[#33](https://github.com/Times-0/Times.io/pull/33)/[#34](https://github.com/Times-0/Times.io/pull/34)). Ninja Sensei entry stubs [#31](https://github.com/Times-0/Times.io/pull/31). **Card-Jitsu Fire** Sensei/mat **entry** stubs + **Fire board MatchRules** (room-gated ``jsen`` ``953``, Dojo Fire mats ``400–403``, ``cjms``, ``rules_key=card_jitsu_fire`` board/energy/battle via ``is``/``cb``/``ct``/``co``/``cc``/``ir``; live deal catalogs / Sensei AI depth / stamps still deferred). **Card-Jitsu Water** Sensei/mat **entry** stubs (room-gated ``jsen`` ``954``, Dojo Water ``816`` mats ``410–413``, ``cjms``) + **Water board MatchRules** (``rules_key=card_jitsu_water``; ``bi``/``pt``/``pm``/``gw`` ``&``-joined ``zm``; see ``docs/card-jitsu-water-board.md``). **Card-Jitsu Snow** **entry** stubs (Snow Dojo ``326`` + game ``996`` ``mpsk`` handoff; no Sensei mats — wiki/Timeline; full Snow board deferred). Card-Jitsu mat **color-bank + deal/hand + power-card MatchRules** (elemental RPS + same/mixed win sets + starter deal + power ids 1–18) + ``z#jmm`` / ``lmm`` / ``jsen`` / ``gwcj`` entry + **Dojo mats `310–313` table→active match XT loop** (`a#jt` → `z#jz`/`uz` → `sz` `CardJitsu` → `z#zm`/`gz` → leave/`zo`); see ``docs/card-jitsu-deal-power.md``. EPF mission **entry** stubs (System Defender ``f#epfgrantreward`` + Spy Drills) land with pipeline #5 — medals stay on EPF opcodes; arcade ``j#jg``/`z#zo`/`z#lz` for room 950 is separate. | Full rules / stamps / overdose for remaining arcade titles (Bean Counters + Puffle Round-Up + Hydro-Hopper + Ice Fishing rules landed): Astro Barrier (after match arena leaves room 900), Puffle party games (Soaker/Feed/Paddle/Shuffle/…), System Defender tower engine, Spy Drills engine, missions; plus Sled / Treasure Hunt beyond thin stubs (TH table loop + sled waddle→arena loop landed); Card-Jitsu Snow board + Fire live deal catalogs / Sensei AI depth / stamps + live crumb card SoR beyond Fire/Water boards + deal/power MatchRules + table loop + Fire/Water/Snow entry stubs |
| 7 | **Product LLM features** (NPC, tooling) | **open** | Chat moderation LLM port landed [#12](https://github.com/Times-0/Times.io/pull/12) (rules + httpx, fail-open). Product NPC/tooling LLM not started. | After product decides NPC/tooling scope |
| 8 | **Igloo / puffle** | **partial** | Join [#17](https://github.com/Times-0/Times.io/pull/17), puffle domain/handlers [#18](https://github.com/Times-0/Times.io/pull/18)/[#19](https://github.com/Times-0/Times.io/pull/19), furniture [#23](https://github.com/Times-0/Times.io/pull/23), care UX [#39](https://github.com/Times-0/Times.io/pull/39), dig/gold/backyard/care-station [#40](https://github.com/Times-0/Times.io/pull/40). AS3 `g#gii` floors/igloos/locations slices + `g#ag`/`g#au`/`g#aloc` buy handlers landed. **Still open:** remaining puffle polish / catalogs | Polish / catalog completeness later |
| 9 | **Economy outbound XT** (`gtc`, …); chat **command registry** / `o#k`/`o#m` | **done** | Landed [#16](https://github.com/Times-0/Times.io/pull/16) (2026-12-07); plugin registry [#47](https://github.com/Times-0/Times.io/pull/47) mounts trusted chat-command modules | Done — revisit only for gaps |
| 10 | **Postgres SoR content catalogs** (rooms, items, floors, …) | **done** | Seed/hydrate [#11](https://github.com/Times-0/Times.io/pull/11); live invalidate → remount [#14](https://github.com/Times-0/Times.io/pull/14) | Done — revisit only for catalog coverage gaps |
| 11 | **Plugin config + isolation** (+ later loader/marketplace) | **partial** | Foundation [#47](https://github.com/Times-0/Times.io/pull/47). **Done (TI-65):** config enable/list (TOML/env Pydantic + in-tree catalog) + hard isolation (fail closed per hook). See [plugin-registry.md](./plugin-registry.md). **Still open:** optional dynamic loader / marketplace — explicit design before untrusted path import (no Timeline MRO). | Marketplace / untrusted loader only after explicit design |

---

## Adjacent open (tracked in deferred-core-basics, not pipeline rows)

These are **not** “parked forever” product deferrals; they are unfinished core/infra seams still called out in [deferred-core-basics.md](./deferred-core-basics.md):

| Gap | Status on `main` |
|-----|------------------|
| Live Postgres **LISTEN/NOTIFY** wiring (`SYNC_MODE=db_listen` default) | **Done** — [#50](https://github.com/Times-0/Times.io/pull/50) `sync/pg_listen.py` + `docs/sync-listen-notify.md` |
| Jump-line confirm (`q#sj`) | **Done** — `q#sj` mints Redis confirm (`handlers/jump/`); room `sjf` + bare `sj` reply |
| Timeline → Times.io data migration script | **Partial** — dry-run/apply mappers for `penguins`, ownership/social (`inventory`/`assets`/`igloo_*`/`friendships`), plus `avatars`/`coins`/`bans`/`ignores`/`friendship_requests`; see [timeline-migration.md](./timeline-migration.md). Full dump / remaining domains / legacy-password login still open |

---

## Rules

1. Do **not** pull these into PR work that is still building world/room foundations unless the user re-prioritizes.  
2. When scheduling one of these, open a tracker task and link this doc.  
3. Prefer adapting the locked stack (Postgres SoR, Redis hot plane, asyncio domain) before introducing a new infrastructure seat.
4. **Stubbed ≠ done.** Memory adapters / XT stubs close the “boundary freeze” task; live brokers, Disney UI, blob stores, and real game rules remain open until explicitly scheduled.
5. **Plugin evolution stays on this pipeline.** Trusted `ModuleRegistry` (#47) is the foundation; config enable/list + hard isolation landed (TI-65); any dynamic loader / marketplace needs an explicit design before untrusted path import — never Timeline-style MRO hot-load in core.

## References

- Project store (canonical planning): `docs/deferred-pipeline.md` under the Times.io Project agent store; remaining-work summary in that store’s `internal/deferred-pipeline-remaining.md`
- In-repo companions: [deferred-core-basics.md](./deferred-core-basics.md), [event-bus-stubs.md](./event-bus-stubs.md), [matchmaking-cluster-stubs.md](./matchmaking-cluster-stubs.md), [friends-cp-firebase-stubs.md](./friends-cp-firebase-stubs.md), [plugin-registry.md](./plugin-registry.md), [sound-studio-broadcast.md](./sound-studio-broadcast.md), [schema-architecture.md](./schema-architecture.md), [timeline-migration.md](./timeline-migration.md)
