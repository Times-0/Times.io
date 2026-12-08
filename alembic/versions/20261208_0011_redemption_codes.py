"""Redemption codes + penguin redemption history

Revision ID: 20261208_0011
Revises: 20261208_0010
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0011"
down_revision: str | None = "20261208_0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "redemption_codes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("type_code", sa.String(length=32), nullable=False, server_default="STANDARD"),
        sa.Column("coins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_uses", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("coins >= 0", name="ck_redemption_codes_coins"),
        sa.CheckConstraint(
            "max_uses IS NULL OR max_uses >= 1",
            name="ck_redemption_codes_max_uses",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_redemption_codes_code"),
    )
    op.create_table(
        "redemption_code_items",
        sa.Column("code_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.CheckConstraint("item_id >= 1", name="ck_redemption_code_items_item_id"),
        sa.ForeignKeyConstraint(["code_id"], ["redemption_codes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("code_id", "item_id", name="pk_redemption_code_items"),
    )
    op.create_table(
        "penguin_redemption_codes",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("code_id", sa.Integer(), nullable=False),
        sa.Column(
            "redeemed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["code_id"], ["redemption_codes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "code_id", name="pk_penguin_redemption_codes"),
    )
    op.create_index(
        "ix_penguin_redemption_codes_penguin_id",
        "penguin_redemption_codes",
        ["penguin_id"],
    )
    op.create_index(
        "ix_penguin_redemption_codes_code_id",
        "penguin_redemption_codes",
        ["code_id"],
    )
    op.create_table(
        "penguin_redemption_books",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("book_id", sa.Integer(), nullable=False),
        sa.Column(
            "redeemed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("book_id >= 1", name="ck_penguin_redemption_books_book_id"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "book_id", name="pk_penguin_redemption_books"),
    )
    op.create_index(
        "ix_penguin_redemption_books_penguin_id",
        "penguin_redemption_books",
        ["penguin_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_penguin_redemption_books_penguin_id",
        table_name="penguin_redemption_books",
    )
    op.drop_table("penguin_redemption_books")
    op.drop_index(
        "ix_penguin_redemption_codes_code_id",
        table_name="penguin_redemption_codes",
    )
    op.drop_index(
        "ix_penguin_redemption_codes_penguin_id",
        table_name="penguin_redemption_codes",
    )
    op.drop_table("penguin_redemption_codes")
    op.drop_table("redemption_code_items")
    op.drop_table("redemption_codes")
