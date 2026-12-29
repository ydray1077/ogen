"""The circulars as the model reads them: a table of contents to choose from, then the chosen sections whole."""
MAX_CHOSEN = 6
MAX_CHARS = 120_000       # all the chosen sections together; the longest single section is ~56,000
HEADING_CHARS = 150       # a chapter's title page: a number, a title and no text of its own
GENERAL = "כללי"


def in_force(iso: str | None) -> str:
    if not iso:
        return ""
    y, m, d = iso.split("-")
    return f", בתוקף מ-{int(d)}.{int(m)}.{y}"


def _headings(outline: list[dict]) -> set[int]:
    """Chapter title pages: listed so the model sees what the chapter is about, but there is nothing to read in them."""
    return {s["section_id"] for s in outline if s["section"] and s["chars"] < HEADING_CHARS and any(
        o["circular_number"] == s["circular_number"] and o["section"].startswith(s["section"] + ".") for o in outline)}


def contents(outline: list[dict]) -> str:
    """Every circular with its sections, a subsection indented under its chapter."""
    headings, out, circular = _headings(outline), [], None
    for s in outline:
        if not s["section_title"]:
            continue
        if s["circular_number"] != circular:
            circular = s["circular_number"]
            out.append(f"\nחוזר {circular}: {s['circular_title']}{in_force(s.get('effective_date'))}")
        mark = "" if s["section_id"] in headings else f"[{s['section_id']}] "
        out.append(f"{'  ' if '.' in s['section'] else ''}{mark}{s['section']} {s['section_title']}".rstrip())
    return "\n".join(out).strip() or "(אין חוזרים)"


def choose(raw, outline: list[dict]) -> list[int]:
    """The ids of the sections to read whole, most important first. The model names them; code checks they exist,
    adds the "general" section of each chosen chapter, and keeps the total within what the model can read.
    Naming only sections that do not exist is an error (asked again); naming none is an answer."""
    if not isinstance(raw, list):
        raise ValueError("sections is not a list")
    by_id = {s["section_id"]: s for s in outline}
    headings = _headings(outline)
    named = [s.get("id") for s in raw if isinstance(s, dict)]
    valid = [i for i in dict.fromkeys(named) if type(i) is int and i in by_id and i not in headings]  # noqa: E721
    if raw and not valid:
        raise ValueError("none of the section ids is in the table of contents")
    valid = valid[:MAX_CHOSEN]
    chapters = {(by_id[i]["circular_number"], by_id[i]["section"].split(".")[0]) for i in valid if "." in by_id[i]["section"]}
    general = [s["section_id"] for s in outline if s["section_title"].strip(" :") == GENERAL and s["section_id"] not in valid
               and "." in s["section"] and (s["circular_number"], s["section"].split(".")[0]) in chapters]
    out, chars = [], 0
    for i in valid + general:
        if out and chars + by_id[i]["chars"] > MAX_CHARS:
            continue
        out.append(i)
        chars += by_id[i]["chars"]
    return out


def whole(sections: list[dict]) -> str:
    """The chosen sections in full. The heading of each says which circular and chapter it belongs to: that is what
    tells the model who the section is for."""
    out = []
    for s in sections:
        chapter = f" | פרק: {s['chapter']}" if s.get("chapter") else ""
        head = (f"### חוזר מנכ\"ל {s['circular_number']} ({s['circular_title']}){in_force(s.get('effective_date'))}{chapter}"
                f" | סעיף {s['section']} {s['section_title']}")
        out.append(head + "\n" + "\n".join(f"[{c['chunk_id']}] {c['text']}" for c in s["chunks"]))
    return "\n\n".join(out) or "(לא נמצאו סעיפים שחלים על האירוע)"
