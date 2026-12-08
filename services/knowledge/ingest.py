"""Load the circulars: chunk, tag, embed, store. Re-running replaces each circular's chunks.

Usage: uv run python ingest.py <root-folder>
"""
import sys
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

import corpus
import models
from bedrock import Embedder
from tagger import Tagger


def run(session: Session, root: Path, embedder: Embedder, tagger: Tagger, log=lambda *_: None) -> dict:
    n_circ = n_chunks = 0
    for circ, chunks in corpus.read(root):
        session.execute(delete(models.CircularRow).where(models.CircularRow.number == circ.number))
        session.add(models.CircularRow(number=circ.number, title=circ.title, label=circ.label, url=circ.url))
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
    client = bedrock.runtime_client(settings().aws_region)
    with db.SessionLocal() as s:
        print(run(s, Path(sys.argv[1]), bedrock.CohereEmbedder(client), HaikuTagger(client), log=print))
