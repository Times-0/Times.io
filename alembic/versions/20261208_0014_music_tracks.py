"""Sound Studio music tracks + likes

Revision ID: 20261208_0014
Revises: 20261208_0013
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261208_0014"
down_revision: str | None = "20261208_0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "music_tracks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("pattern", sa.Text(), nullable=False),
        sa.Column(
            "sharing",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_at",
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
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_music_tracks_penguin_id", "music_tracks", ["penguin_id"])

    op.create_table(
        "music_track_likes",
        sa.Column("penguin_id", sa.Integer(), nullable=False),
        sa.Column("track_id", sa.Integer(), nullable=False),
        sa.Column(
            "liked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["penguin_id"], ["penguins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["track_id"], ["music_tracks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("penguin_id", "track_id", name="pk_music_track_likes"),
        sa.UniqueConstraint("penguin_id", "track_id", name="uq_music_track_likes"),
    )
    op.create_index(
        "ix_music_track_likes_track_id",
        "music_track_likes",
        ["track_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_music_track_likes_track_id", table_name="music_track_likes")
    op.drop_table("music_track_likes")
    op.drop_index("ix_music_tracks_penguin_id", table_name="music_tracks")
    op.drop_table("music_tracks")
