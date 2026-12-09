"""Load the psychology / school-practice guides: one chunk set per page, tagged by the source's topics.
No model call for tags (the research already assigned topics and hats per source).

Usage: uv run python ingest_psych.py <sources.yaml> <text-dir>
"""
import re
import sys
from pathlib import Path

import yaml
from sqlalchemy import delete
from sqlalchemy.orm import Session

import corpus
import models
from bedrock import Embedder

COLLECTION = "psychology"
_PAGE = re.compile(r"^\[עמוד (\d+)\]\s*$", re.M)
TOPIC_TAGS = {1: "development", 2: "self_harm_concern", 3: "harm_at_home", 4: "violence", 5: "trauma",
              6: "parents", 7: "sel"}


def pages(text: str) -> list[tuple[int, str]]:
    marks = list(_PAGE.finditer(text))
    return [(int(m.group(1)), text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)])
            for i, m in enumerate(marks)]


def run(session: Session, manifest: Path, text_dir: Path, embedder: Embedder, log=lambda *_: None) -> dict:
    sources = yaml.safe_load(manifest.read_text(encoding="utf-8"))["sources"]
    done, missing, n_chunks = 0, [], 0
    for src in sources:
        path = text_dir / f"{src['id']}.txt"
        if not path.exists():
            missing.append(src["id"])
            continue
        session.execute(delete(models.CircularRow).where(models.CircularRow.number == src["id"]))
        session.add(models.CircularRow(
            number=src["id"], title=src["title"], label=str(src.get("year") or ""), url=src["url"],
            collection=COLLECTION, publisher=src["publisher"], license=src["license"],
            commercial_ok=bool(src["commercial_ok"]), topics=list(src["topics"]), hats=list(src["hats"])))
        session.flush()
        tags = sorted({TOPIC_TAGS[t] for t in src["topics"]})
        pieces = [(f"עמ' {n}", piece) for n, body in pages(path.read_text(encoding="utf-8"))
                  for piece in corpus.split(body) if len(piece.strip()) >= 60]
        vectors = embedder.embed([f"{src['title']}\n{p}" for _, p in pieces], "document") if pieces else []
        for i, ((section, piece), v) in enumerate(zip(pieces, vectors, strict=True)):
            session.add(models.ChunkRow(circular_number=src["id"], collection=COLLECTION, section=section,
                                        section_title=src["title"], ordinal=i, text=piece, tags=tags, embedding=v))
        session.commit()
        done += 1
        n_chunks += len(pieces)
        log(f"{src['id']}: {len(pieces)} chunks")
    return {"sources": done, "chunks": n_chunks, "missing": missing}


if __name__ == "__main__":
    import bedrock
    import db
    from config import settings

    db.init_schema()
    with db.SessionLocal() as s:
        print(run(s, Path(sys.argv[1]), Path(sys.argv[2]),
                  bedrock.CohereEmbedder(bedrock.runtime_client(settings().aws_region)), log=print))
