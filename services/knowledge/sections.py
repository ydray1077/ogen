"""The circulars by section: the table of contents, and whole sections. A section is a run of chunks with the same
number and title inside one circular; its id is its first chunk's id."""
import itertools

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

import models


def _chapter(section: str, titles: dict[str, str]) -> str:
    """"5.3" → the title of section "5": it says who and what the whole chapter is about."""
    top, dot, _ = section.partition(".")
    return titles.get(top, "") if dot else ""


def read(session: Session) -> list[dict]:
    """Every circular section in reading order: {id, chapter, circular, chunks}."""
    C, K = models.ChunkRow, models.CircularRow
    rows = session.execute(select(C, K).options(defer(C.embedding)).join(K, K.number == C.circular_number)
                           .where(C.collection == "circulars").order_by(C.circular_number, C.ordinal)).all()
    out = []
    for _, circular in itertools.groupby(rows, key=lambda r: r[0].circular_number):
        circular = list(circular)
        titles: dict[str, str] = {}
        for c, _k in circular:
            titles.setdefault(c.section, c.section_title)
        for (section, _t), run in itertools.groupby(circular, key=lambda r: (r[0].section, r[0].section_title)):
            run = list(run)
            out.append({"id": run[0][0].id, "chapter": _chapter(section, titles), "circular": run[0][1],
                        "chunks": [c for c, _k in run]})
    return out
