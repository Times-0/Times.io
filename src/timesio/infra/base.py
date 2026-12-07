"""SQLAlchemy declarative base for mapped table classes."""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """ORM declarative base for the green Times.io schema."""
