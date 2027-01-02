from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.saved_analysis import (
        SavedAnalysis,
        SavedAnalysisRecomputeBatch,
        SavedAnalysisRecomputeJob,
    )


class DataTable(Base):
    __tablename__ = "tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(32))
    entry_mode: Mapped[str] = mapped_column(String(16), default="raw")
    summary_sd_kind: Mapped[str | None] = mapped_column(String(8), nullable=True)
    columns: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    rows: Mapped[list[list[str | None]]] = mapped_column(JSON, default=list)
    graph_export_defaults: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    graph_settings: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    volcano_graph_settings: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    roc_graph_settings: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    bland_altman_graph_settings: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    auc_graph_settings: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    project: Mapped[Project] = relationship(back_populates="tables")
    saved_analyses: Mapped[list[SavedAnalysis]] = relationship(
        back_populates="table", cascade="all, delete-orphan", passive_deletes=True
    )
    saved_analysis_recompute_batch: Mapped[SavedAnalysisRecomputeBatch | None] = relationship(
        back_populates="table", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
    saved_analysis_recompute_job: Mapped[SavedAnalysisRecomputeJob | None] = relationship(
        back_populates="table", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
