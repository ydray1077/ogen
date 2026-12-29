"""Code checks on the model's plan. Quotes come from knowledge, never from the model."""
import re

from ordering import WHEN

KINDS = ("must", "must_not", "recommended")
MAX_BASIS = 3
_QUOTES = {"'": "['׳]", '"': '["״]', "׳": "['׳]", "״": '["״]'}


def _pattern(excerpt: str) -> re.Pattern | None:
    """The excerpt as a pattern that tolerates line breaks and the two spellings of geresh/gershayim."""
    words = excerpt.split()
    if not words:
        return None
    return re.compile(r"\s+".join("".join(_QUOTES.get(ch, re.escape(ch)) for ch in w) for w in words))


def highlights(quote: str, basis) -> list[list[int]]:
    """Where in the quote the line's basis sentences are: [start, end] spans, only for excerpts that appear in the
    section as written. The model names the sentences; the spans come from the section itself."""
    if not isinstance(basis, list):
        return []
    spans = []
    for b in basis[:MAX_BASIS]:
        p = _pattern(b) if isinstance(b, str) and len(b.strip()) >= 8 else None
        if p and (m := p.search(quote)):
            spans.append([m.start(), m.end()])
    return sorted(spans)


def drop_superseded(lines: list, conflicts, retrieved: dict[int, dict]) -> tuple[list, int]:
    """Two sections from different circulars that overlap or contradict: the newer circular wins. The model names
    the pairs; the dates decide. A pair with a missing or equal date drops nothing."""
    older: set[int] = set()
    for pair in conflicts if isinstance(conflicts, list) else []:
        if not (isinstance(pair, list) and len(pair) == 2 and all(type(i) is int and i in retrieved for i in pair)):  # noqa: E721
            continue
        a, b = (retrieved[i].get("effective_date") for i in pair)
        if a and b and a != b:
            older.add(pair[0] if a < b else pair[1])
    kept = [l for l in lines if not (isinstance(l, dict) and l.get("chunk_id") in older)]
    return kept, len(lines) - len(kept)


def _attach(line: dict, chunk: dict) -> dict:
    return {"quote": chunk["text"], "circular_number": chunk["circular_number"],
            "circular_title": chunk["circular_title"], "section": chunk["section"],
            "section_title": chunk["section_title"], "collection": chunk.get("collection", "circulars"),
            "publisher": chunk.get("publisher", ""), "effective_date": chunk.get("effective_date"),
            "highlights": highlights(chunk["text"], line.get("basis"))}


def _text(line) -> str:
    raw = line.get("text")
    return raw.strip() if isinstance(raw, str) else ""


def _entry(line):
    e = line.get("entry")
    return e if isinstance(e, str) else None


def check(lines: list, retrieved: dict[int, dict], kinds: tuple[str, ...] = KINDS) -> tuple[list[dict], int]:
    """Must / must-not lines: the chunk belongs to a section that was chosen for this event and given to the model.
    One chunk often lists several duties, so it may support several lines, but never the same line twice."""
    kept: list[dict] = []
    seen: set[tuple[str, int, str]] = set()
    for line in lines:
        if not isinstance(line, dict):
            continue
        kind, cid, text = line.get("kind"), line.get("chunk_id"), _text(line)
        chunk = retrieved.get(cid) if type(cid) is int else None  # noqa: E721 — bool is not an id
        if kind not in kinds or not text or chunk is None or (kind, cid, text) in seen:
            continue
        seen.add((kind, cid, text))
        kept.append({"kind": kind, "text": text, "chunk_id": cid, "entry": _entry(line),
                     "when": line.get("when") if line.get("when") in WHEN else None, **_attach(line, chunk)})
    return kept, len(lines) - len(kept)


def check_recommended(lines: list, retrieved: dict[int, dict], hats: tuple[str, ...]) -> tuple[list[dict], int]:
    """Recommended lines: a known hat, and a chunk that was retrieved (a professional source or a circular)."""
    kept: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for line in lines:
        if not isinstance(line, dict):
            continue
        hat, cid, text = line.get("hat"), line.get("chunk_id"), _text(line)
        chunk = retrieved.get(cid) if type(cid) is int else None  # noqa: E721
        if hat not in hats or not text or chunk is None or (hat, cid) in seen:
            continue
        seen.add((hat, cid))
        kept.append({"kind": "recommended", "hat": hat, "text": text, "chunk_id": cid, "entry": _entry(line),
                     **_attach(line, chunk)})
    return kept, len(lines) - len(kept)


MAX_SCHOOL_LINES, MAX_CONFLICTS = 4, 10


def _id(raw, pool: dict[int, dict]) -> int | None:
    return raw if type(raw) is int and raw in pool else None  # noqa: E721 — bool is not an id


def check_conflicts(conflicts, regs: dict[int, dict], circ: dict[int, dict]) -> list[dict]:
    """School regulations vs. a circular. Kept only if both sections were given to the model; the quotes and the
    highlighted sentences come from the sections themselves."""
    out, seen = [], set()
    for c in conflicts if isinstance(conflicts, list) else []:
        if not isinstance(c, dict):
            continue
        s_id, c_id, note = _id(c.get("school_chunk"), regs), _id(c.get("circular_chunk"), circ), c.get("note")
        if s_id is None or c_id is None or not isinstance(note, str) or not note.strip() or (s_id, c_id) in seen:
            continue
        seen.add((s_id, c_id))
        s, k = regs[s_id], circ[c_id]
        out.append({"note": note.strip()[:400],
                    "school": {"chunk_id": s_id, "quote": s["text"], "section": s["section"],
                               "section_title": s["section_title"], "highlights": highlights(s["text"], c.get("school_basis"))},
                    "circular": {"chunk_id": c_id, "quote": k["text"], "circular_number": k["circular_number"],
                                 "circular_title": k["circular_title"], "section": k["section"],
                                 "section_title": k["section_title"], "effective_date": k.get("effective_date"),
                                 "highlights": highlights(k["text"], c.get("circular_basis"))}})
    return out[:MAX_CONFLICTS]


def check_school(lines: list, regs: dict[int, dict], conflicted: set[int]) -> tuple[list[dict], int]:
    """Lines from the school regulations: cite a regulations section that was given to the model, once each, and
    never a section that contradicts a circular (the circular prevails)."""
    kept: list[dict] = []
    seen: set[int] = set()
    for line in lines:
        if not isinstance(line, dict) or line.get("kind") != "school":
            continue
        cid, text = _id(line.get("chunk_id"), regs), _text(line)
        if cid is None or not text or cid in conflicted or cid in seen or len(kept) >= MAX_SCHOOL_LINES:
            continue
        seen.add(cid)
        kept.append({"kind": "school", "text": text, "chunk_id": cid, "entry": _entry(line), **_attach(line, regs[cid])})
    return kept, len(lines) - len(kept)
