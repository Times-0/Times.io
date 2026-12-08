"""Mail postcard catalog + penguin mailbox

Revision ID: 20261208_0005
Revises: 20261208_0004
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0005"
down_revision: str | None = "20261208_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "postcards",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "penguin_mail",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("recipient_id", sa.Integer(), nullable=False),
        sa.Column("sender_id", sa.Integer(), nullable=True),
        sa.Column("postcard_type_id", sa.Integer(), nullable=False),
        sa.Column("details", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("sender_nickname", sa.String(length=32), nullable=False, server_default="sys"),
        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("opened", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.ForeignKeyConstraint(["recipient_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["penguins.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["postcard_type_id"], ["postcards.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_penguin_mail_recipient_id", "penguin_mail", ["recipient_id"])
    op.create_index("ix_penguin_mail_sender_id", "penguin_mail", ["sender_id"])
    op.create_index("ix_penguin_mail_postcard_type_id", "penguin_mail", ["postcard_type_id"])


def downgrade() -> None:
    op.drop_index("ix_penguin_mail_postcard_type_id", table_name="penguin_mail")
    op.drop_index("ix_penguin_mail_sender_id", table_name="penguin_mail")
    op.drop_index("ix_penguin_mail_recipient_id", table_name="penguin_mail")
    op.drop_table("penguin_mail")
    op.drop_table("postcards")
