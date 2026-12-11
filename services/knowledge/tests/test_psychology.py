from pathlib import Path

from sqlalchemy import select

import db
import ingest_psych
import models
from conftest import AGENT
from fakes import FakeEmbedder

FIX = Path(__file__).parent / "fixtures" / "psych"


def load(embedder):
    with db.SessionLocal() as s:
        return ingest_psych.run(s, FIX / "sources.yaml", FIX / "text", embedder)


def test_ingest_psychology_by_page_with_source_metadata(client, embedder):
    out = load(embedder)
    assert out["sources"] == 2 and out["missing"] == ["P3"]
    with db.SessionLocal() as s:
        rows = s.scalars(select(models.ChunkRow).where(models.ChunkRow.collection == "psychology")).all()
        src = s.get(models.CircularRow, "P2")
    assert {r.section for r in rows} == {"עמ' 1", "עמ' 2"}
    assert src.collection == "psychology" and src.commercial_ok is True and src.hats == ["authoritative"]


def test_psychology_search_is_separate_from_circulars(client, embedder):
    load(embedder)
    r = client.post("/search", json={"query": "רוצה למות", "collection": "psychology", "k": 5}, headers=AGENT)
    assert r.status_code == 200
    hits = r.json()
    assert hits and all(h["collection"] == "psychology" for h in hits)
    assert hits[0]["circular_number"] == "P1" and hits[0]["publisher"] == "גוף בדוי"
    circ = client.post("/search", json={"query": "רוצה למות", "types": ["self_harm_concern"]}, headers=AGENT).json()
    assert all(h["collection"] == "circulars" for h in circ)


def test_circular_search_still_needs_types(client):
    assert client.post("/search", json={"query": "x"}, headers=AGENT).status_code == 422


def test_query_embeddings_are_cached(client, embedder):
    client.post("/search", json={"query": "אלימות", "types": ["violence"]}, headers=AGENT)
    n = len(embedder.calls)
    client.post("/search", json={"query": "אלימות", "types": ["violence"], "k": 3}, headers=AGENT)
    assert len(embedder.calls) == n
