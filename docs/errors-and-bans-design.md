# Errors and bans design (clarity bar)

Canonical copy also lives in the Times.io project store:
`/cursor/stores/bc-dd463132-14d5-4ace-849f-322ace37b4ad/docs/errors-and-bans-design.md`.

**Status:** locked design for Phase A foundations (2026-12-07 PT).

## Layering

```text
Domain decision → typed DomainError (.wire) → WireError → ErrorPacket → XT e
```

No magic wire ints or ban reason strings in handlers/services.

## Enums

- `BanDurationKind` — `hours` → 601, `minutes` → 602
- `BanReasonCode` — durable reason codes for `bans.reason_code`
- `ModerationAction` — warn / mute / kick / ban / unban
- `CoinLedgerReason` — ledger `reason_code` vocabulary

## Domain errors

- `BanActiveError` — active ban; `.wire` picks 601/602 from remaining duration
- `InsufficientFundsError` — maps to `WireError.INSUFFICIENT_FUNDS`
- Existing: `CapacityError`, `FeatureNotAvailable`, `ProtocolError`, …

## Ban DTO

`BanRecord` (Pydantic) with `is_active` / `duration_kind` / `to_active_error`. Persistence is the `bans` table (see schema-3nf-design) — not `penguins.banned_until`.

## Non-goals

Chat LLM moderation landed with rules + httpx port (fail-open timeout). Mod-tool handlers (`o#k` / `o#m`) stay deferred.
