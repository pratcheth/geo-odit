import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    Enum,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    Integer,
    Boolean,
    Float,
    Numeric,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, UUIDType


class TrackingFrequency(str, enum.Enum):
    weekly = "weekly"
    daily = "daily"


class TrackingPlatform(str, enum.Enum):
    """AI search platforms that can be queried for brand mentions."""
    perplexity = "perplexity"
    claude = "claude"
    openai = "openai"
    gemini = "gemini"


class TrackerStatus(str, enum.Enum):
    """Top-level tracker run status, mirrored on snapshots."""
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class BrandTracker(BaseModel):
    """User-configured brand tracking job.

    One tracker = one brand being monitored on one project. The tracker holds
    the static configuration (brand name, competitors, prompts, platforms,
    frequency). Each scheduled run creates one BrandTrackingSnapshot.
    """

    __tablename__ = "brand_trackers"
    __table_args__ = (
        Index("ix_brand_tracker_project_created", "project_id", "created_at"),
        Index("ix_brand_tracker_user_created", "user_id", "created_at"),
        # Used by the dispatcher beat task to find due trackers cheaply.
        Index("ix_brand_tracker_enabled_next_run", "enabled", "next_run_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("users.id"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("projects.id"), nullable=False
    )

    brand_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # List of competitor brand names (strings). Max 10 enforced in schema.
    competitors: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # List of prompt strings. Max bounded by plan (5/15/30). Not null, default [].
    prompts: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # List of TrackingPlatform string values. Max bounded by plan.
    platforms: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    frequency: Mapped[TrackingFrequency] = mapped_column(
        Enum(TrackingFrequency), default=TrackingFrequency.weekly, nullable=False
    )

    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Next scheduled run. Computed on create and after each run. Indexed so
    # the dispatch_due_trackers beat task can cheaply find due trackers.
    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Most recent run's completion time, for UI "last run N minutes ago".
    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user = relationship("User")
    project = relationship("Project")
    snapshots = relationship(
        "BrandTrackingSnapshot",
        back_populates="tracker",
        cascade="all, delete-orphan",
        order_by="BrandTrackingSnapshot.captured_at.desc()",
    )


class BrandTrackingSnapshot(BaseModel):
    """One execution of a tracker — a point-in-time measurement of Share of
    AI Voice, citation rate, sentiment, and per-platform breakdown.

    Each snapshot has N BrandMention children (one per prompt × platform).
    """

    __tablename__ = "brand_tracking_snapshots"
    __table_args__ = (
        Index(
            "ix_snapshot_tracker_captured",
            "tracker_id",
            "captured_at",
        ),
    )

    tracker_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(),
        ForeignKey("brand_trackers.id", ondelete="CASCADE"),
        nullable=False,
    )
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    status: Mapped[TrackerStatus] = mapped_column(
        Enum(TrackerStatus), default=TrackerStatus.pending, nullable=False
    )

    # Share of AI Voice = successful queries where brand was mentioned /
    # total successful queries. Stored 0-100. Nullable until completion.
    share_of_voice: Mapped[float | None] = mapped_column(Float, nullable=True)
    # % of brand mentions that included a citation link to the brand's domain.
    citation_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Average rank position where brand appears in the answer (1 = first mentioned).
    avg_position: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Average sentiment score -1..1.
    sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    total_queries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    successful_queries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Sum of api_cost_usd across all child mentions, pre-computed for cheap
    # cost reporting without scanning the mentions table.
    cost_usd: Mapped[float] = mapped_column(
        Numeric(10, 6), default=0, nullable=False
    )

    # Aggregated per-platform and per-competitor breakdowns computed at
    # completion time. Schema:
    #   {
    #     "by_platform": {"perplexity": {"sov": 45.0, "queries": 10}, ...},
    #     "competitor_sov": {"CompetitorA": 30.0, ...}
    #   }
    results: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    tracker = relationship("BrandTracker", back_populates="snapshots")
    mentions = relationship(
        "BrandMention",
        back_populates="snapshot",
        cascade="all, delete-orphan",
    )


class BrandMention(BaseModel):
    """Single (prompt × platform) query result. Records whether the brand
    was mentioned, at what position, citation URL, sentiment, and the raw
    excerpt for debugging / auditability.
    """

    __tablename__ = "brand_mentions"
    __table_args__ = (
        Index("ix_mention_snapshot", "snapshot_id"),
    )

    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(),
        ForeignKey("brand_tracking_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )

    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    platform: Mapped[TrackingPlatform] = mapped_column(
        Enum(TrackingPlatform), nullable=False
    )

    was_mentioned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Rank in the answer (1-based). Null if not mentioned.
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Citation URL if the platform linked to the brand's domain.
    citation_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    # Sentiment -1..1. Null if not mentioned.
    sentiment: Mapped[float | None] = mapped_column(Float, nullable=True)

    # List of competitor names that were also mentioned in the same response.
    competitors_mentioned: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list
    )

    # Up to 500 chars around the brand mention for UI display + auditability.
    # Legal note: retention policy TBD (GDPR — see plan open items).
    raw_response_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

    # AI-generated one-line summary of what the platform said about the brand.
    mention_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Cost of this single API call in USD. Used for per-user cost reporting
    # and rollup into snapshot.cost_usd.
    api_cost_usd: Mapped[float] = mapped_column(
        Numeric(10, 6), default=0, nullable=False
    )

    # If the platform query failed, the error is stored here and
    # was_mentioned stays False.
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    snapshot = relationship("BrandTrackingSnapshot", back_populates="mentions")
