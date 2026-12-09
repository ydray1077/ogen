"""Code checks on the model's plan. Quotes come from knowledge, never from the model."""
KINDS = ("must", "must_not", "recommended")


def _attach(line: dict, chunk: dict) -> dict:
    return {"quote": chunk["text"], "circular_number": chunk["circular_number"],
            "circular_title": chunk["circular_title"], "section": chunk["section"],
            "section_title": chunk["section_title"], "collection": chunk.get("collection", "circulars"),
            "publisher": chunk.get("publisher", "")}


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
