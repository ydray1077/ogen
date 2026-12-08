"""Code checks on the model's plan. Quotes come from knowledge, never from the model."""
KINDS = ("must", "must_not", "recommended")


def check(lines: list[dict], retrieved: dict[int, dict], file_types: set[str]) -> tuple[list[dict], int]:
    allowed_tags = set(file_types) | {"general"}
    kept: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for line in lines:
        kind, cid, text = line.get("kind"), line.get("chunk_id"), (line.get("text") or "").strip()
        chunk = retrieved.get(cid) if isinstance(cid, int) else None
        if (kind not in KINDS or not text or chunk is None or not (set(chunk["tags"]) & allowed_tags)
                or (kind, cid) in seen):
            continue
        seen.add((kind, cid))
        kept.append({"kind": kind, "text": text, "chunk_id": cid, "quote": chunk["text"],
                     "circular_number": chunk["circular_number"], "circular_title": chunk["circular_title"],
                     "section": chunk["section"], "section_title": chunk["section_title"]})
    return kept, len(lines) - len(kept)
