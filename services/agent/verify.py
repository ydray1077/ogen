"""Code checks on the model's plan. Quotes come from knowledge, never from the model."""
KINDS = ("must", "must_not", "recommended")


def check(lines: list[dict], retrieved: dict[int, dict], file_types: set[str]) -> tuple[list[dict], int]:
    allowed_tags = set(file_types) | {"general"}
    kept: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for line in lines:
        if not isinstance(line, dict):
            continue
        kind, cid, raw = line.get("kind"), line.get("chunk_id"), line.get("text")
        text = raw.strip() if isinstance(raw, str) else ""
        chunk = retrieved.get(cid) if type(cid) is int else None  # noqa: E721 — bool is not an id
        if (kind not in KINDS or not text or chunk is None or not (set(chunk["tags"]) & allowed_tags)
                or (kind, cid) in seen):
            continue
        seen.add((kind, cid))
        entry = line.get("entry")
        kept.append({"kind": kind, "text": text, "chunk_id": cid, "quote": chunk["text"],
                     "entry": entry if isinstance(entry, str) else None,
                     "circular_number": chunk["circular_number"], "circular_title": chunk["circular_title"],
                     "section": chunk["section"], "section_title": chunk["section_title"]})
    return kept, len(lines) - len(kept)
