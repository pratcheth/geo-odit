import enum
from sqlalchemy import String, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel


class PlanType(str, enum.Enum):
    free = "free"
    starter = "starter"
    pro = "pro"
    agency = "agency"


class User(BaseModel):
    __tablename__ = "users"

    clerk_id: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    plan: Mapped[PlanType] = mapped_column(Enum(PlanType), default=PlanType.free, nullable=False)

    projects = relationship("Project", back_populates="user", cascade="all, delete-orphan")
    subscription = relationship("Subscription", back_populates="user", uselist=False)
    audits = relationship("Audit", back_populates="user")
    branding_settings = relationship("BrandingSettings", back_populates="user", uselist=False)
