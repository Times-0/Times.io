"""Postgres LISTEN/NOTIFY helpers and MemorySyncListenBridge contracts."""

from __future__ import annotations

import pytest

from timesio.content import ContentCatalogService, ContentPack, MemoryCatalogRepository
from timesio.content.crumbs import RoomCrumb
from timesio.content.definitions import PlaceDefinition
from timesio.domain.world import WorldEngine
from timesio.enums import RoomKind, SyncChannel, SyncMode
from timesio.sync import (
    PG_ENVELOPE_CHANNEL,
    MemorySyncListenBridge,
    SyncDispatcher,
    decode_notify_payload,
    encode_notify_payload,
    pg_channel_for_sync,
    sqlalchemy_dsn_to_asyncpg,
    sync_channel_from_pg,
)
from timesio.sync.pg_listen import PostgresSyncListenBridge


def test_sqlalchemy_dsn_to_asyncpg() -> None:
    assert (
        sqlalchemy_dsn_to_asyncpg(
            "postgresql+asyncpg://timesio:timesio@localhost:5432/timesio"
        )
        == "postgresql://timesio:timesio@localhost:5432/timesio"
    )


def test_pg_channel_roundtrip_for_sync_channels() -> None:
    for member in SyncChannel:
        pg_name = pg_channel_for_sync(member.value)
        assert "." not in pg_name
        assert pg_name.startswith("timesio_")
        assert sync_channel_from_pg(pg_name) == member.value


def test_envelope_codec_roundtrip() -> None:
    raw = encode_notify_payload(SyncChannel.COINS_CHANGED.value, "42")
    channel, payload = decode_notify_payload(raw)
    assert channel == SyncChannel.COINS_CHANGED.value
    assert payload == "42"
    assert decode_notify_payload("99") == ("", "99")
    assert decode_notify_payload("") == ("", "")


def test_envelope_rejects_oversized_payload() -> None:
    with pytest.raises(ValueError, match="NOTIFY payload"):
        encode_notify_payload("catalog", "x" * 9000)


def test_postgres_bridge_channel_set_includes_envelope() -> None:
    bridge = PostgresSyncListenBridge(
        dsn="postgresql+asyncpg://timesio:timesio@localhost:5432/timesio"
    )
    assert PG_ENVELOPE_CHANNEL in bridge._pg_channels
    assert pg_channel_for_sync(SyncChannel.CATALOG_PLACES.value) in bridge._pg_channels


@pytest.mark.asyncio
async def test_simulated_notify_remounts_catalog_via_memory_bridge() -> None:
    """Invalidate → remount across a simulated NOTIFY (no Refresh polling)."""
    repo = MemoryCatalogRepository()
    bridge = MemorySyncListenBridge()
    sync = SyncDispatcher(mode=SyncMode.DB_LISTEN, listen_bridge=bridge)
    catalogs = ContentCatalogService(repository=repo, sync=sync)
    catalogs.bind_sync(sync)
    await sync.start()

    await catalogs.seed_pack(
        ContentPack(rooms=(RoomCrumb(internal_id=1, ext_id=100, name="town"),)),
        publish=False,
    )
    engine = WorldEngine(world_id="1", capacity=20, seed_builtin_places=False)
    await catalogs.hydrate_world(engine)
    room_before = engine.rooms.get_by_ext(100)
    assert room_before is not None
    assert room_before.definition.name == "town"

    await repo.upsert_places(
        [PlaceDefinition(ext_id=100, name="Town Hall", kind=RoomKind.PLACE, max_users=80)]
    )
    await sync.notify_db_change(SyncChannel.CATALOG_PLACES.value)
    assert catalogs.snapshot is not None
    assert catalogs.snapshot.rooms[0].name == "Town Hall"
    room_after = engine.rooms.get_by_ext(100)
    assert room_after is not None
    assert room_after.definition.name == "Town Hall"
    assert bridge.notified == [(SyncChannel.CATALOG_PLACES.value, "")]
