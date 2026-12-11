import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from config import EMBED_DIM


class Base(DeclarativeBase):
    pass


class CircularRow(Base):
    """A source document: a director-general circular, or (collection "psychology") a professional guide."""
    __tablename__ = "circulars"
    number: Mapped[str] = mapped_column(String(80), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    collection: Mapped[str] = mapped_column(String(20), default="circulars", server_default="circulars")
    publisher: Mapped[str] = mapped_column(Text, default="", server_default="")
    license: Mapped[str] = mapped_column(Text, default="", server_default="")
    commercial_ok: Mapped[bool] = mapped_column(default=False, server_default="false")
    topics: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list, server_default="{}")
    hats: Mapped[list[str]] = mapped_column(ARRAY(String(20)), default=list, server_default="{}")
    effective_date: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)  # circulars: in force from


class ChunkRow(Base):
    __tablename__ = "chunks"
    # No ANN index on purpose: ~1,200 rows search exactly in milliseconds, and an HNSW index would
    # filter after its candidate list and could return fewer than k rows for a narrow type filter.
    id: Mapped[int] = mapped_column(primary_key=True)
    circular_number: Mapped[str] = mapped_column(ForeignKey("circulars.number", ondelete="CASCADE"))
    collection: Mapped[str] = mapped_column(String(20), default="circulars", server_default="circulars")
    section: Mapped[str] = mapped_column(String(40))
    section_title: Mapped[str] = mapped_column(Text)
    ordinal: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    embedding = mapped_column(Vector(EMBED_DIM))


class RegulationMeta(Base):
    """The school's regulations file (one row, id 1), if uploaded. Its sections live in chunks, collection
    "regulations"; `mode` is "full" (short: the agent reads every section) or "search"."""
    __tablename__ = "regulations"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(Text)
    uploaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    chars: Mapped[int]
    mode: Mapped[str] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(Text)
