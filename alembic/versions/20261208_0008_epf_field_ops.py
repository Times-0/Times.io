"""EPF agent / field-ops / COM messages + items.is_epf

Revision ID: 20261208_0008
Revises: 20261208_0007
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0008"
down_revision: str | None = "20261208_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "items",
        sa.Column(
            "is_epf",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.create_table(
        "epf_agents",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column(
            "is_agent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "field_op_status",
            sa.SmallInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "career_medals",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "agent_medals",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "last_field_op",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "com_message_read_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "field_op_status >= 0 AND field_op_status <= 2",
            name="ck_epf_agents_field_op_status",
        ),
        sa.CheckConstraint("career_medals >= 0", name="ck_epf_agents_career_medals"),
        sa.CheckConstraint("agent_medals >= 0", name="ck_epf_agents_agent_medals"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", name="pk_epf_agents"),
    )
    op.create_table(
        "epf_com_messages",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("character_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_epf_com_messages"),
    )
    op.create_index(
        "ix_epf_com_messages_created_at",
        "epf_com_messages",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_epf_com_messages_created_at", table_name="epf_com_messages")
    op.drop_table("epf_com_messages")
    op.drop_table("epf_agents")
    op.drop_column("items", "is_epf")
