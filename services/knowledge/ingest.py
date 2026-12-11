"""Load the circulars: chunk, tag, embed, store. Re-running replaces each circular's chunks.

Usage: uv run python ingest.py <root-folder>
       uv run python ingest.py --dates-only <root-folder>   (set in-force dates; keeps chunks and vectors)
"""
import datetime
import sys
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

import corpus
import models
from bedrock import Embedder
from tagger import Tagger


def _date(iso: str | None) -> datetime.date | None:
    return datetime.date.fromisoformat(iso) if iso else None


def set_dates(session: Session, root: Path) -> dict[str, str | None]:
    """Only the in-force dates, for circulars already loaded: no re-tagging, no re-embedding."""
    out = {}
    for circ, _ in corpus.read(root):
        row = session.get(models.CircularRow, circ.number)
        if row is not None:
            row.effective_date = _date(circ.effective_date)
            out[circ.number] = circ.effective_date
    session.commit()
    return out


def run(session: Session, root: Path, embedder: Embedder, tagger: Tagger, log=lambda *_: None) -> dict:
    n_circ = n_chunks = 0
    for circ, chunks in corpus.read(root):
        session.execute(delete(models.CircularRow).where(models.CircularRow.number == circ.number))
        session.add(models.CircularRow(number=circ.number, title=circ.title, label=circ.label, url=circ.url,
                                       effective_date=_date(circ.effective_date)))
        session.flush()
        tags = [tagger.tags(c.text, f"{circ.title} · {c.section} {c.section_title}") for c in chunks]
        vectors = embedder.embed([f"{c.section_title}\n{c.text}" for c in chunks], "document") if chunks else []
        for c, t, v in zip(chunks, tags, vectors, strict=True):
            session.add(models.ChunkRow(circular_number=circ.number, section=c.section, section_title=c.section_title,
                                        ordinal=c.ordinal, text=c.text, tags=t, embedding=v))
        session.commit()
        n_circ += 1
        n_chunks += len(chunks)
        log(f"{circ.number}: {len(chunks)} chunks" + ("  WARNING: no text found" if not chunks else ""))
    return {"circulars": n_circ, "chunks": n_chunks}


if __name__ == "__main__":
    import bedrock
    import db
    from config import settings
    from tagger import HaikuTagger

    db.init_schema()
    if sys.argv[1] == "--dates-only":
        with db.SessionLocal() as s:
            print(set_dates(s, Path(sys.argv[2])))
        sys.exit(0)
    client = bedrock.runtime_client(settings().aws_region)
    with db.SessionLocal() as s:
        print(run(s, Path(sys.argv[1]), bedrock.CohereEmbedder(client), HaikuTagger(client), log=print))
