from sqlalchemy import func, select

import db
import ingest
import models
from conftest import FIX
from fakes import FakeEmbedder, FakeTagger


def count(model):
    with db.SessionLocal() as s:
        return s.scalar(select(func.count()).select_from(model))


def test_ingest_counts_and_tags(loaded):
    assert loaded["circulars"] == 3
    assert loaded["chunks"] == count(models.ChunkRow) > 3
    with db.SessionLocal() as s:
        tags = {t for row in s.scalars(select(models.ChunkRow.tags)) for t in row}
    assert {"violence", "self_harm_concern"} <= tags


def test_ingest_embeds_as_documents(embedder, loaded):
    assert {k for k, _ in embedder.calls} == {"document"}


def test_ingest_twice_no_duplicates(loaded):
    before = count(models.ChunkRow)
    with db.SessionLocal() as s:
        ingest.run(s, FIX, FakeEmbedder(), FakeTagger())
    assert count(models.ChunkRow) == before
    assert count(models.CircularRow) == 3


def test_dates_only_sets_dates_without_touching_chunks(embedder):
    import models
    from fakes import FakeTagger
    with db.SessionLocal() as s:
        ingest.run(s, FIX, embedder, FakeTagger())
        s.get(models.CircularRow, "111").effective_date = None
        s.commit()
        before = s.query(models.ChunkRow).count()
        calls = len(getattr(embedder, "calls", []))
        assert ingest.set_dates(s, FIX) == {"111": "2023-05-28", "222": "1999-10-03", "333": None}
        assert str(s.get(models.CircularRow, "111").effective_date) == "2023-05-28"
        assert s.query(models.ChunkRow).count() == before and len(getattr(embedder, "calls", [])) == calls
