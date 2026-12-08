from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from config import EMBED_DIM


class Base(DeclarativeBase):
    pass


class CircularRow(Base):
    __tablename__ = "circulars"
    number: Mapped[str] = mapped_column(String(80), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)


class ChunkRow(Base):
    __tablename__ = "chunks"
    # No ANN index on purpose: ~1,200 rows search exactly in milliseconds, and an HNSW index would
    # filter after its candidate list and could return fewer than k rows for a narrow type filter.
    id: Mapped[int] = mapped_column(primary_key=True)
    circular_number: Mapped[str] = mapped_column(ForeignKey("circulars.number", ondelete="CASCADE"))
    section: Mapped[str] = mapped_column(String(40))
    section_title: Mapped[str] = mapped_column(Text)
    ordinal: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    embedding = mapped_column(Vector(EMBED_DIM))
