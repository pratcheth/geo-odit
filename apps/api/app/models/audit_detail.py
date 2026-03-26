import enum
import uuid

from sqlalchemy import Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class AuditCategory(str, enum.Enum):
    citability = "citability"
    crawlers = "crawlers"
    brand = "brand"
    content = "content"


class AuditDetail(BaseModel):
    __tablename__ = "audit_details"

    audit_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("audits.id"), index=True, nullable=False
    )
    category: Mapped[AuditCategory] = mapped_column(Enum(AuditCategory), nullable=False)
    findings: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    recommendations: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    audit = relationship("Audit", back_populates="details")
