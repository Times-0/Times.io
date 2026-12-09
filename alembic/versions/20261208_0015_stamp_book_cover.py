"""Stamp book cover theme + placements

Revision ID: 20261208_0015
Revises: 20261208_0014
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0015"
down_revision: str | None = "20261208_0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "stamp_book_covers",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("color", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("highlight", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("pattern", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("icon", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id"),
    )

    op.create_table(
        "stamp_book_cover_stamps",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("stamp_id", sa.Integer(), nullable=False),
        sa.Column("x", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("y", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rotation", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("depth", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["stamp_id"], ["stamps.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "stamp_id"),
    )

    op.create_table(
        "stamp_book_cover_items",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("x", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("y", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rotation", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("depth", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "item_id"),
    )


def downgrade() -> None:
    op.drop_table("stamp_book_cover_items")
    op.drop_table("stamp_book_cover_stamps")
    op.drop_table("stamp_book_covers")
