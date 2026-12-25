"""
SQLAlchemy declarative base shared by the ORM models.
"""

from sqlalchemy.orm import DeclarativeBase


# Lớp cha của mọi model: class kế thừa Base được SQLAlchemy coi là một bảng,
# và được ghi vào Base.metadata (Alembic dùng để tạo migration).
class Base(DeclarativeBase):
    """Base declarative class cho toàn bộ models."""
    pass
