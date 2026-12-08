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
    assert loaded["circulars"] == 2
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
    assert count(models.CircularRow) == 2
