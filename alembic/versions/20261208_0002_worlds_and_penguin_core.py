"""worlds table + penguin language/color/banned_until

Revision ID: 20261208_0002
Revises: 20261207_0001
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0002"
down_revision: str | None = "20261207_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "worlds",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("host", sa.String(length=255), nullable=False, server_default="0.0.0.0"),
        sa.Column("port", sa.Integer(), nullable=False, server_default="9875"),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="200"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.add_column(
        "penguins",
        sa.Column("language", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "penguins",
        sa.Column("color", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "penguins",
        sa.Column("banned_until", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("penguins", "banned_until")
    op.drop_column("penguins", "color")
    op.drop_column("penguins", "language")
    op.drop_table("worlds")
