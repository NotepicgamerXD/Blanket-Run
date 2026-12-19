"""Shared DeclarativeBase for all SQLAlchemy models.

This module provides a single shared base class that all models should inherit from.
This ensures all tables are registered in the same metadata, allowing cross-module
foreign keys to work correctly.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared base class for all domain models."""

    pass