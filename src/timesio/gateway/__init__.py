"""Asyncio TCP gateways (login + world) and framing helpers.

Heavy gateway classes are imported from their modules to avoid import cycles
with ``domain.session`` → ``gateway.connection``.
"""

from timesio.gateway.framing import NULFramer, read_nul_line, write_nul_line

__all__ = ["NULFramer", "read_nul_line", "write_nul_line"]
