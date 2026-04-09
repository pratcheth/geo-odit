import enum
import uuid
from datetime import datetime

from sqlalchemy import String, Text, Enum, DateTime, ForeignKey, Index, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, UUIDType


class SiteAuditType(str, enum.Enum):
    multi_page = "multi_page"
    competitor_comparison = "competitor_comparison"


class SiteAuditStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class AuditRole(str, enum.Enum):
    """Role of an individual audit within a SiteAudit parent.

    `single` — standalone audit (no parent SiteAudit, historical default)
    `primary` — the main site being audited in a multi-page or competitor run
    `page` — additional page of the primary domain in a multi-page run
    `competitor` — competitor site in a competitor comparison run
    """
    single = "single"
    primary = "primary"
    page = "page"
    competitor = "competitor"


class SiteAudit(BaseModel):
    __tablename__ = "site_audits"
    __table_args__ = (
        Index("ix_site_audit_project_created", "project_id", "created_at"),
        Index("ix_site_audit_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUIDType(), ForeignKey("users.id"), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUIDType(), ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    audit_type: Mapped[SiteAuditType] = mapped_column(Enum(SiteAuditType), nullable=False)
    seed_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status: Mapped[SiteAuditStatus] = mapped_column(
        Enum(SiteAuditStatus), default=SiteAuditStatus.pending, nullable=False
    )

    # Target page count requested (bounded by plan quota). The number of actual
    # child audits may be smaller if discovery found fewer pages.
    max_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Aggregated scores across child audits (averages for multi_page,
    # per-entity for competitor_comparison). Nullable until completion.
    aggregate_scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User")
    project = relationship("Project")
    audits = relationship(
        "Audit",
        back_populates="site_audit",
        cascade="all, delete-orphan",
        foreign_keys="Audit.site_audit_id",
    )
