"""Shared pure helpers for Timeline → Times.io row mapping."""

from __future__ import annotations

from datetime import UTC, datetime

from timesio.migrate.errors import MigrationError, MigrationFault


def as_int(value: object, *, field: str) -> int:
    if isinstance(value, bool):
        raise MigrationError(
            MigrationFault.SOURCE_ROW_INVALID,
            f"{field} must be int, got bool",
        )
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return int(value.strip())
        except ValueError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"{field} must be int, got {value!r}",
            ) from exc
    raise MigrationError(
        MigrationFault.SOURCE_ROW_INVALID,
        f"{field} must be int, got {type(value)!r}",
    )


def as_optional_int(value: object, *, field: str, zero_as_none: bool = False) -> int | None:
    if value is None:
        return None
    parsed = as_int(value, field=field)
    if zero_as_none and parsed == 0:
        return None
    return parsed


def as_datetime(value: object, *, field: str = "timestamp") -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value
    raise MigrationError(
        MigrationFault.SOURCE_ROW_INVALID,
        f"{field} must be datetime|None, got {type(value)!r}",
    )


def as_bool(value: object, *, field: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip() in {"0", "1"}:
        return value.strip() == "1"
    raise MigrationError(
        MigrationFault.SOURCE_ROW_INVALID,
        f"{field} must be bool|0|1, got {value!r}",
    )
