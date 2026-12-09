"""Owned puffle care-item inventory stacks

Revision ID: 20261208_0012
Revises: 20261208_0011
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0012"
down_revision: str | None = "20261208_0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "owned_puffle_care_items",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("item_id >= 1", name="ck_owned_puffle_care_items_item_id"),
        sa.CheckConstraint(
            "quantity >= 0",
            name="ck_owned_puffle_care_items_quantity",
        ),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint(
            "penguin_id",
            "item_id",
            name="pk_owned_puffle_care_items",
        ),
    )
    op.create_index(
        "ix_owned_puffle_care_items_penguin_id",
        "owned_puffle_care_items",
        ["penguin_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_owned_puffle_care_items_penguin_id",
        table_name="owned_puffle_care_items",
    )
    op.drop_table("owned_puffle_care_items")
