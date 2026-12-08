"""Ninja Sensei entry: elemental ranks + owned cards

Revision ID: 20261208_0010
Revises: 20261208_0009
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0010"
down_revision: str | None = "20261208_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ninja_progress",
        sa.Column("fire_rank", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "ninja_progress",
        sa.Column("fire_progress", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "ninja_progress",
        sa.Column("water_rank", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "ninja_progress",
        sa.Column("water_progress", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "ninja_progress",
        sa.Column("snow_rank", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "ninja_progress",
        sa.Column("snow_progress", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "ninja_cards",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("card_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint("card_id >= 1", name="ck_ninja_cards_card_id"),
        sa.CheckConstraint("quantity >= 1", name="ck_ninja_cards_quantity"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "card_id", name="pk_ninja_cards"),
    )
    op.create_index("ix_ninja_cards_penguin_id", "ninja_cards", ["penguin_id"])


def downgrade() -> None:
    op.drop_index("ix_ninja_cards_penguin_id", table_name="ninja_cards")
    op.drop_table("ninja_cards")
    op.drop_column("ninja_progress", "snow_progress")
    op.drop_column("ninja_progress", "snow_rank")
    op.drop_column("ninja_progress", "water_progress")
    op.drop_column("ninja_progress", "water_rank")
    op.drop_column("ninja_progress", "fire_progress")
    op.drop_column("ninja_progress", "fire_rank")
