"""Penguin stamp book recent flag for gmres sync

Revision ID: 20261208_0007
Revises: 20261208_0006
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0007"
down_revision: str | None = "20261208_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "penguin_stamps",
        sa.Column(
            "is_recent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("penguin_stamps", "is_recent")
