"""Legacy Timeline password markers (MD5 is never a valid Argon2id hash)."""

from __future__ import annotations

import re

from timesio.migrate.errors import MigrationError, MigrationFault

LEGACY_MD5_PREFIX = "$timesio$legacy-md5$"
_MD5_HEX = re.compile(r"^[0-9a-fA-F]{32}$")


def encode_legacy_md5(password_md5: str) -> str:
    """Store Timeline MD5 under an explicit marker for a later rehash-on-login track.

    Argon2id verification rejects this string today — migrated accounts cannot
    authenticate until a dedicated legacy-verify / force-reset path lands.
    """
    cleaned = password_md5.strip().lower()
    if not _MD5_HEX.fullmatch(cleaned):
        raise MigrationError(
            MigrationFault.LEGACY_PASSWORD_REQUIRED,
            f"expected 32-char MD5 hex, got {password_md5!r}",
        )
    return f"{LEGACY_MD5_PREFIX}{cleaned}"


def is_legacy_md5_marker(password_hash: str) -> bool:
    return password_hash.startswith(LEGACY_MD5_PREFIX)


def decode_legacy_md5(password_hash: str) -> str | None:
    if not is_legacy_md5_marker(password_hash):
        return None
    digest = password_hash.removeprefix(LEGACY_MD5_PREFIX)
    if not _MD5_HEX.fullmatch(digest):
        return None
    return digest.lower()
