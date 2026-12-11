"""Code checks on the model's plan. Quotes come from knowledge, never from the model."""
import re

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


def check(lines: list, retrieved: dict[int, dict], file_types: set[str],
          kinds: tuple[str, ...] = KINDS) -> tuple[list[dict], int]:
    """Must / must-not lines: the chunk was retrieved, is a circular tagged for the file's types (or general),
    and each chunk supports a kind once."""
    allowed_tags = set(file_types) | {"general"}
    kept: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for line in lines:
        if not isinstance(line, dict):
            continue
        kind, cid, text = line.get("kind"), line.get("chunk_id"), _text(line)
        chunk = retrieved.get(cid) if type(cid) is int else None  # noqa: E721 — bool is not an id
        if (kind not in kinds or not text or chunk is None or not (set(chunk["tags"]) & allowed_tags)
                or (kind, cid) in seen):
            continue
        seen.add((kind, cid))
        kept.append({"kind": kind, "text": text, "chunk_id": cid, "entry": _entry(line), **_attach(line, chunk)})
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
