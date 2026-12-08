"""Owned toys / redemption bag inventory

Revision ID: 20261208_0009
Revises: 20261208_0008
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0009"
down_revision: str | None = "20261208_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "owned_toys",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("toy_id", sa.Integer(), nullable=False),
        sa.Column(
            "acquired_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("toy_id >= 1", name="ck_owned_toys_toy_id"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "toy_id", name="pk_owned_toys"),
    )
    op.create_index("ix_owned_toys_penguin_id", "owned_toys", ["penguin_id"])


def downgrade() -> None:
    op.drop_index("ix_owned_toys_penguin_id", table_name="owned_toys")
    op.drop_table("owned_toys")
