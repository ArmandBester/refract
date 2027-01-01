from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.custom_equation import SavedCustomEquation
    from app.models.layout import Layout
    from app.models.table import DataTable
    from app.models.user import User


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    owner: Mapped[User] = relationship(back_populates="projects")
    tables: Mapped[list[DataTable]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )
    saved_custom_equations: Mapped[list[SavedCustomEquation]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )
    layouts: Mapped[list[Layout]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )
