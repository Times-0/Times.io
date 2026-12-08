"""Argon2id password hashing (no MD5)."""

from __future__ import annotations

from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


class PasswordHasher:
    """OOP wrapper around ``argon2-cffi`` PasswordHasher (Argon2id by default)."""

    def __init__(self, hasher: Argon2Hasher | None = None) -> None:
        # Library default scheme is Argon2id.
        self._hasher = hasher if hasher is not None else Argon2Hasher()

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        return self._hasher.check_needs_rehash(password_hash)
