"""Read the director-general circulars export (one folder per circular, manifest.json, one file per section)
and cut it into paragraph chunks. Pure: no database, no network."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

MIN_SECTION_CHARS = 40
_TOC = re.compile(r"^\.?(\d+(?:\.\d+)*)\.?\s*(.*)$", re.S)
_BLOCK = re.compile(r"(?:[^\n]*\S[^\n]*(?:\n|$))+")          # consecutive non-blank lines
_SENTENCE_END = re.compile(r"(?<=[.?!])\s+")


@dataclass(frozen=True)
class Circular:
    number: str
    title: str
    label: str
    url: str
    effective_date: str | None = None   # ISO date the circular is in force from: the newer one wins a conflict


_VALID_FROM = re.compile(r"תקפה מתאריך:\s*(\d{1,2})\.(\d{1,2})\.(\d{4})")
_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר",
           "דצמבר"]
_HEBREW_DATE = re.compile(r"(\d{1,2})\s+ב(" + "|".join(_MONTHS) + r")\s+(\d{4})")


def effective_date(header: str) -> str | None:
    """The date a circular is in force from, read from its header: "הוראה תקפה מתאריך: 28.5.2023", else the
    first written date ("31 ביולי 2022", as in the publication line or an old circular's "3 באוקטובר 1999")."""
    if m := _VALID_FROM.search(header):
        d, mo, y = m.groups()
        return f"{y}-{int(mo):02d}-{int(d):02d}"
    if m := _HEBREW_DATE.search(header):
        d, month, y = m.groups()
        return f"{y}-{_MONTHS.index(month) + 1:02d}-{int(d):02d}"
    return None


@dataclass(frozen=True)
class Chunk:
    circular_number: str
    section: str
    section_title: str
    ordinal: int
    text: str


def parse_toc_title(raw: str | None) -> tuple[str, str]:
    if not raw:
        return "", ""
    raw = raw.strip()
    raw = re.sub(r"^(\d) \.(\d)", r"\1\2", raw)  # "1 .0.1x" (RTL-mangled "10.1") → "10.1x"
    m = _TOC.match(raw)
    if not m:
        return "", raw
    return m.group(1), m.group(2).strip()


def _number(folder: str, title: str) -> str:
    parts = folder.split("_", 2)
    if len(parts) >= 2 and parts[1].isdigit():
        return parts[1]
    # Old-style circulars, e.g. 'תשס/2(א) 2.1-2 התמודדות ...'
    m = re.match(r"^(\S+)[\s ]+([\d.\-]+)", title)
    return f"{m.group(1)} {m.group(2)}" if m else title.strip()


def _spans(text: str, start: int, end: int, pattern: re.Pattern | None) -> list[tuple[int, int]]:
    """Sub-spans of text[start:end] cut after sentence ends (pattern) — or None to keep the whole span."""
    if pattern is None:
        return [(start, end)]
    out, s = [], start
    for m in pattern.finditer(text, start, end):
        out.append((s, m.start()))
        s = m.end()
    out.append((s, end))
    return [(a, b) for a, b in out if text[a:b].strip()]


def _pack(text: str, spans: list[tuple[int, int]], limit: int) -> list[str]:
    pieces: list[str] = []
    cur: tuple[int, int] | None = None
    for a, b in spans:
        if cur and b - cur[0] <= limit:
            cur = (cur[0], b)
            continue
        if cur:
            pieces.append(text[cur[0]:cur[1]].strip())
        cur = (a, b)
    if cur:
        pieces.append(text[cur[0]:cur[1]].strip())
    return pieces


def _hard_cut(piece: str, limit: int) -> list[str]:
    out = []
    while len(piece) > limit:
        cut = piece.rfind(" ", 0, limit)
        cut = cut if cut > limit // 2 else limit
        out.append(piece[:cut].strip())
        piece = piece[cut:].strip()
    return out + ([piece] if piece else [])


def split(text: str, limit: int = 900) -> list[str]:
    """Paragraph-packed pieces, each ≤ limit and an exact (trimmed) substring of text."""
    blocks = [(m.start(), m.end()) for m in _BLOCK.finditer(text) if m.group().strip()]
    spans: list[tuple[int, int]] = []
    for a, b in blocks:
        spans += _spans(text, a, b, _SENTENCE_END if b - a > limit else None)
    pieces: list[str] = []
    for p in _pack(text, spans, limit):
        pieces += _hard_cut(p, limit) if len(p) > limit else [p]
    return [p for p in pieces if p]


_CHAPTER = re.compile(r"^([1-9])\.[ \t]+(\S.*)$", re.M)


def chapters(text: str) -> list[tuple[str, str, str]]:
    """For circulars exported as one block: (number, title, body) per chapter "N. title", numbers 1, 2, 3...
    in order. Lines that start with other numbers are body text. Text before chapter 1 is front matter."""
    found, want = [], 1
    for m in _CHAPTER.finditer(text):
        if int(m.group(1)) == want:
            found.append(m)
            want += 1
    out = []
    for i, m in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        out.append((m.group(1), m.group(2).strip(), text[m.end():end]))
    return out


def read(root: Path, limit: int = 900) -> list[tuple[Circular, list[Chunk]]]:
    out: list[tuple[Circular, list[Chunk]]] = []
    seen: set[str] = set()
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        manifest = folder / "manifest.json"
        if "דף_הבית" in folder.name or not manifest.exists():
            continue
        m = json.loads(manifest.read_text(encoding="utf-8"))
        title = (m.get("title") or "").replace(" ", " ").strip()
        number = _number(folder.name, title)
        if number in seen:
            continue
        seen.add(number)
        header = "\n".join((root / s["file"]).read_text(encoding="utf-8") for s in m["sections"]
                           if s["order"] == 0 and (root / s["file"]).is_file())
        circ = Circular(number=number, title=title, label=m.get("siduri_label") or "", url=m.get("url_given") or "",
                        effective_date=effective_date(header))
        chunks: list[Chunk] = []
        for s in sorted(m["sections"], key=lambda s: s["order"]):
            path = root / s["file"]
            if s["order"] == 0 or "_OCR_" in path.name or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            if len(text.strip()) < MIN_SECTION_CHARS:
                continue
            section, section_title = parse_toc_title(s.get("toc_title"))
            for piece in split(text, limit):
                chunks.append(Chunk(number, section, section_title, len(chunks), piece))
        if not chunks:  # exported as a single block (order 0 only): cut it at its chapter headings
            body = [root / s["file"] for s in m["sections"] if s["order"] == 0 and (root / s["file"]).is_file()]
            for path in body:
                for section, section_title, text in chapters(path.read_text(encoding="utf-8")):
                    for piece in split(text, limit):
                        chunks.append(Chunk(number, section, section_title, len(chunks), piece))
        out.append((circ, chunks))
    return out
