import enum
import uuid
from datetime import datetime

from sqlalchemy import String, Float, Text, Enum, DateTime, ForeignKey, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, UUIDType


class AuditStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class Audit(BaseModel):
    __tablename__ = "audits"
    __table_args__ = (
        Index("ix_audit_project_created", "project_id", "created_at"),
        Index("ix_audit_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUIDType(), ForeignKey("users.id"), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUIDType(), ForeignKey("projects.id"), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status: Mapped[AuditStatus] = mapped_column(Enum(AuditStatus), default=AuditStatus.pending, nullable=False)

    # Scores — 6-dimension GEO model
    geo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    citability_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    brand_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    eeat_score: Mapped[float | None] = mapped_column(Float, nullable=True)          # was content_quality_score
    technical_score: Mapped[float | None] = mapped_column(Float, nullable=True)     # was crawler_score
    schema_score: Mapped[float | None] = mapped_column(Float, nullable=True)        # new
    platform_score: Mapped[float | None] = mapped_column(Float, nullable=True)      # new
    business_type: Mapped[str | None] = mapped_column(String(50), nullable=True)    # new
    platform_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # new
    score_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # new
    benchmark_context: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # new
    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    results: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="audits")
    project = relationship("Project", back_populates="audits")
    details = relationship("AuditDetail", back_populates="audit", cascade="all, delete-orphan")
