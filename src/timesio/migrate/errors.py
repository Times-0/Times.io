"""Typed faults for the Timeline → Times.io migration track."""

from __future__ import annotations

from enum import StrEnum


class MigrationFault(StrEnum):
    """Named migration failures (no magic strings at call sites)."""

    INVALID_SOURCE_DSN = "invalid_source_dsn"
    INVALID_TARGET_DSN = "invalid_target_dsn"
    UNKNOWN_ENTITY = "unknown_entity"
    SOURCE_ROW_INVALID = "source_row_invalid"
    APPLY_WITHOUT_TARGET = "apply_without_target"
    LEGACY_PASSWORD_REQUIRED = "legacy_password_required"


class MigrationError(Exception):
    """Domain exception for migration CLI / runner failures."""

    def __init__(self, fault: MigrationFault, detail: str = "") -> None:
        self.fault = fault
        self.detail = detail
        message = fault.value if not detail else f"{fault.value}: {detail}"
        super().__init__(message)
