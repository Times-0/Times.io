"""Redemption-code category (`red#`) — join, redeem, catalog cart.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``XTPacket('rjs'|'rsc'|'rscrt', ext='red')`` contracts.
AS2 + AS3 share join / standard redeem; AS3 also uses CATALOG treasure cart.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.redeem.router import redeem_router


class RedeemCodeBody(BaseModel):
    """``red#rsc`` args: promotional / catalog code string."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(min_length=1, max_length=64)


class RedeemCatalogCartBody(BaseModel):
    """``red#rscrt`` args: code + comma-separated treasure cart choices."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(min_length=1, max_length=64)
    choices: str = ""


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.redeem.cart import redeem_catalog_cart  # noqa: E402
from timesio.protocol.handlers.redeem.code import redeem_code  # noqa: E402
from timesio.protocol.handlers.redeem.join import join_redeem  # noqa: E402

__all__ = [
    "RedeemCatalogCartBody",
    "RedeemCodeBody",
    "join_redeem",
    "redeem_catalog_cart",
    "redeem_code",
    "redeem_router",
]
