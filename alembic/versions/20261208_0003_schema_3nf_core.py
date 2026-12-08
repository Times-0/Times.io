"""3NF core: profiles, memberships, bans, coin_balances; slim penguins

Revision ID: 20261208_0003
Revises: 20261208_0002
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0003"
down_revision: str | None = "20261208_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "penguin_profiles",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("nickname", sa.String(length=32), nullable=False),
        sa.Column("language", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("color", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("head", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("face", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("neck", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("body", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("hand", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("feet", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("flag", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("photo", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avatar", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("moderator", sa.Integer(), nullable=False, server_default="0"),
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
        "memberships",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_memberships_penguin_id", "memberships", ["penguin_id"])
    op.create_table(
        "bans",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("reason_code", sa.String(length=32), nullable=False),
        sa.Column("issued_by_id", sa.Integer(), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["issued_by_id"], ["penguins.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bans_penguin_id", "bans", ["penguin_id"])
    op.create_table(
        "coin_balances",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("balance", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id"),
    )

    op.execute(
        """
        INSERT INTO penguin_profiles (
            penguin_id, nickname, language, color, moderator
        )
        SELECT
            id,
            nickname,
            language,
            color,
            moderator
        FROM penguins
        """
    )
    op.execute(
        """
        INSERT INTO coin_balances (penguin_id, balance)
        SELECT id, coins_balance FROM penguins
        """
    )
    op.execute(
        """
        INSERT INTO memberships (penguin_id, starts_at, ends_at)
        SELECT id, created_at, NULL
        FROM penguins
        WHERE is_member IS TRUE
        """
    )
    op.execute(
        """
        INSERT INTO bans (penguin_id, reason_code, starts_at, ends_at)
        SELECT id, 'manual', created_at, banned_until
        FROM penguins
        WHERE banned_until IS NOT NULL
        """
    )

    op.alter_column("coin_ledger", "reason", new_column_name="reason_code")

    op.drop_column("penguins", "banned_until")
    op.drop_column("penguins", "color")
    op.drop_column("penguins", "language")
    op.drop_column("penguins", "coins_balance")
    op.drop_column("penguins", "is_member")
    op.drop_column("penguins", "moderator")
    op.drop_column("penguins", "nickname")


def downgrade() -> None:
    op.add_column(
        "penguins",
        sa.Column("nickname", sa.String(length=32), nullable=False, server_default=""),
    )
    op.add_column(
        "penguins",
        sa.Column("moderator", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "penguins",
        sa.Column("is_member", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "penguins",
        sa.Column("coins_balance", sa.Integer(), nullable=False, server_default="0"),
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

    op.execute(
        """
        UPDATE penguins AS p
        SET
            nickname = pr.nickname,
            language = pr.language,
            color = pr.color,
            moderator = pr.moderator
        FROM penguin_profiles AS pr
        WHERE pr.penguin_id = p.id
        """
    )
    op.execute(
        """
        UPDATE penguins AS p
        SET coins_balance = cb.balance
        FROM coin_balances AS cb
        WHERE cb.penguin_id = p.id
        """
    )
    op.execute(
        """
        UPDATE penguins AS p
        SET is_member = TRUE
        WHERE EXISTS (
            SELECT 1 FROM memberships m
            WHERE m.penguin_id = p.id
              AND m.starts_at <= now()
              AND (m.ends_at IS NULL OR m.ends_at > now())
        )
        """
    )
    op.execute(
        """
        UPDATE penguins AS p
        SET banned_until = b.ends_at
        FROM bans AS b
        WHERE b.penguin_id = p.id
          AND b.revoked_at IS NULL
          AND b.starts_at <= now()
          AND (b.ends_at IS NULL OR b.ends_at > now())
        """
    )

    op.alter_column("coin_ledger", "reason_code", new_column_name="reason")

    op.drop_table("coin_balances")
    op.drop_index("ix_bans_penguin_id", table_name="bans")
    op.drop_table("bans")
    op.drop_index("ix_memberships_penguin_id", table_name="memberships")
    op.drop_table("memberships")
    op.drop_table("penguin_profiles")
