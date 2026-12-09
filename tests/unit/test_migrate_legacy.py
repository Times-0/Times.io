"""Legacy MD5 password marker helpers."""

from __future__ import annotations

import pytest

from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.legacy import (
    LEGACY_MD5_PREFIX,
    decode_legacy_md5,
    encode_legacy_md5,
    is_legacy_md5_marker,
)


def test_encode_decode_roundtrip() -> None:
    digest = "5f4dcc3b5aa765d61d8327deb882cf99"
    marker = encode_legacy_md5(digest.upper())
    assert marker == f"{LEGACY_MD5_PREFIX}{digest}"
    assert is_legacy_md5_marker(marker)
    assert decode_legacy_md5(marker) == digest


def test_rejects_non_md5() -> None:
    with pytest.raises(MigrationError) as excinfo:
        encode_legacy_md5("not-an-md5")
    assert excinfo.value.fault is MigrationFault.LEGACY_PASSWORD_REQUIRED


def test_argon2_style_hash_is_not_legacy() -> None:
    assert is_legacy_md5_marker("$argon2id$v=19$m=65536,t=3,p=4$abc") is False
    assert decode_legacy_md5("$argon2id$v=19$m=65536,t=3,p=4$abc") is None
