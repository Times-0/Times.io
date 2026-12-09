"""Puffle dig / backyard / hat columns

Revision ID: 20261208_0013
Revises: 20261208_0012
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0013"
down_revision: str | None = "20261208_0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "puffles",
        sa.Column(
            "backyard",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "puffles",
        sa.Column(
            "hat",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "puffles",
        sa.Column(
            "has_dug",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.create_check_constraint(
        "ck_puffles_hat_nonneg",
        "puffles",
        "hat >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_puffles_hat_nonneg", "puffles", type_="check")
    op.drop_column("puffles", "has_dug")
    op.drop_column("puffles", "hat")
    op.drop_column("puffles", "backyard")
