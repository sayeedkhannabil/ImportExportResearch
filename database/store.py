import os
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase

from pipelines.refresh import DATA

DATA.mkdir(exist_ok=True, parents=True)
engine = create_engine(
    os.getenv("DATABASE_URL", f"sqlite:///{DATA / 'research.sqlite'}"),
    pool_pre_ping=True,
)


class Base(DeclarativeBase):
    pass


class Entry(Base):
    __tablename__ = "research"
    id = Column(String(36), primary_key=True)
    kind = Column(String(30), nullable=False)
    title = Column(String(300), nullable=False)
    region = Column(String(80), nullable=False)
    payload = Column(JSON, nullable=False)
    updated = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    __table_args__ = (Index("ix_research_region_kind", "region", "kind"),)


class Evidence(Base):
    __tablename__ = "research_evidence"
    id = Column(String(36), primary_key=True)
    research_id = Column(
        String(36), ForeignKey("research.id", ondelete="CASCADE"), nullable=False
    )
    observed = Column(Date, nullable=False)
    kind = Column(String(20), nullable=False)
    detail = Column(JSON, nullable=False)
    __table_args__ = (Index("ix_evidence_history", "research_id", "kind", "observed"),)
