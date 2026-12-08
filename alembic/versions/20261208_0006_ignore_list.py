"""Ignore / block list edges

Revision ID: 20261208_0006
Revises: 20261208_0005
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0006"
down_revision: str | None = "20261208_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ignore_list",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("ignore_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("penguin_id <> ignore_id", name="ck_ignore_list_not_self"),
        sa.ForeignKeyConstraint(["ignore_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "ignore_id", name="pk_ignore_list"),
    )
    op.create_index("ix_ignore_list_penguin_id", "ignore_list", ["penguin_id"])
    op.create_index("ix_ignore_list_ignore_id", "ignore_list", ["ignore_id"])


def downgrade() -> None:
    op.drop_index("ix_ignore_list_ignore_id", table_name="ignore_list")
    op.drop_index("ix_ignore_list_penguin_id", table_name="ignore_list")
    op.drop_table("ignore_list")
