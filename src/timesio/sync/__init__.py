"""Live sync dispatcher (SYNC_MODE). Default db_listen — stub for now."""

from __future__ import annotations

from timesio.infra.config import SyncMode


class SyncDispatcher:
    """Skeleton only; NOTIFY / events wiring comes after room foundation."""

    def __init__(self, mode: SyncMode = SyncMode.DB_LISTEN) -> None:
        self.mode = mode

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None
