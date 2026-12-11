"""School regulations (תקנון בית ספרי): optional, one file per school, complementing the circulars.

The text is always split into sections and embedded, so every part has an id the plan can cite and highlight.
`mode` says how the agent reads them: "full" (short — every section goes into the prompt) or "search" (long —
only the sections found for each concern)."""
import datetime
import io
import re
from pathlib import PurePath
from typing import Protocol

from sqlalchemy import delete
from sqlalchemy.orm import Session

import corpus
import models
from config import VISION_MODEL
from errors import ApiError

NUMBER = "school-regulations"
TITLE = "תקנון בית הספר"
COLLECTION = "regulations"
FULL_LIMIT = 12_000        # characters of extracted text that still go into the prompt in full (about 4–5 pages)
MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 60
MIN_PAGE_TEXT = 40         # a PDF page with less text than this is treated as scanned and read as an image
SECTION_LIMIT = 900

IMAGES = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp"}


class Reader(Protocol):
    def read_image(self, data: bytes, fmt: str) -> str: ...


READ_PROMPT = """זהו עמוד מתקנון של בית ספר. העתק את כל הטקסט שבו, מילה במילה, בסדר הקריאה (מימין לשמאל, מלמעלה למטה).
שמור על כותרות, מספור סעיפים ומעברי פסקה. אל תוסיף הסברים, אל תתרגם ואל תתקן. אם אין טקסט, החזר תשובה ריקה."""


class ClaudeReader:
    """Reads Hebrew from images with Claude on Bedrock (AWS Textract does not read Hebrew)."""

    def __init__(self, client):
        self.client = client

    def read_image(self, data, fmt):
        resp = self.client.converse(
            modelId=VISION_MODEL,
            messages=[{"role": "user", "content": [{"image": {"format": fmt, "source": {"bytes": data}}},
                                                   {"text": READ_PROMPT}]}],
            inferenceConfig={"maxTokens": 8000})
        return "".join(b.get("text", "") for b in resp["output"]["message"]["content"] if isinstance(b, dict))


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _pdf(data: bytes, reader: Reader) -> str:
    import pypdfium2 as pdfium

    try:
        doc = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as e:
        raise ApiError(422, "BAD_FILE", "The PDF could not be opened") from e
    if len(doc) > MAX_PAGES:
        raise ApiError(413, "TOO_MANY_PAGES", f"At most {MAX_PAGES} pages", {"pages": len(doc)})
    pages = []
    for page in doc:
        text = page.get_textpage().get_text_range()
        if len(text.strip()) < MIN_PAGE_TEXT:
            buf = io.BytesIO()
            page.render(scale=2).to_pil().save(buf, format="PNG")
            text = reader.read_image(buf.getvalue(), "png")
        pages.append(text)
    return "\n\n".join(pages)


def _docx(data: bytes) -> str:
    from docx import Document

    try:
        d = Document(io.BytesIO(data))
    except Exception as e:  # not a zip / not a Word file
        raise ApiError(422, "BAD_FILE", "The Word file could not be opened") from e
    parts = [p.text for p in d.paragraphs]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n\n".join(p for p in parts if p.strip())


def extract(name: str, data: bytes, reader: Reader) -> str:
    ext = PurePath(name).suffix.lower()
    if ext in (".md", ".txt"):
        text = data.decode("utf-8-sig", errors="replace")
    elif ext == ".docx":
        text = _docx(data)
    elif ext == ".pdf":
        text = _pdf(data, reader)
    elif ext in IMAGES:
        text = reader.read_image(data, IMAGES[ext])
    elif ext == ".doc":
        raise ApiError(415, "DOC_NOT_SUPPORTED", "Old .doc files are not supported; save the file as DOCX")
    else:
        raise ApiError(415, "UNSUPPORTED_FORMAT", "Supported formats: PDF, MD, DOCX, PNG, JPG",
                       {"extension": ext})
    text = _clean(text)
    if not text:
        raise ApiError(422, "NO_TEXT", "No readable text was found in the file")
    return text


def mode_for(text: str) -> str:
    return "full" if len(text) <= FULL_LIMIT else "search"


def _title(piece: str) -> str:
    first = piece.strip().split("\n", 1)[0].strip(" #*")
    return first[:80]


def remove(session: Session) -> bool:
    found = session.get(models.RegulationMeta, 1) is not None
    session.execute(delete(models.ChunkRow).where(models.ChunkRow.circular_number == NUMBER))
    session.execute(delete(models.CircularRow).where(models.CircularRow.number == NUMBER))
    session.execute(delete(models.RegulationMeta))
    return found


def store(session: Session, name: str, text: str, embedder) -> dict:
    """Replaces any previous regulations. Embeds before deleting, so a Bedrock failure keeps the old file."""
    pieces = corpus.split(text, SECTION_LIMIT)
    vectors = embedder.embed(pieces, "document")
    remove(session)
    session.flush()
    session.add(models.CircularRow(number=NUMBER, title=TITLE, label=name, url="", collection=COLLECTION,
                                   publisher="בית הספר"))
    session.flush()
    for i, (piece, vec) in enumerate(zip(pieces, vectors, strict=True)):
        session.add(models.ChunkRow(circular_number=NUMBER, collection=COLLECTION, section=str(i + 1),
                                    section_title=_title(piece), ordinal=i, text=piece, tags=["general"],
                                    embedding=vec))
    meta = models.RegulationMeta(id=1, filename=name, uploaded_at=datetime.datetime.now(datetime.UTC),
                                 chars=len(text), mode=mode_for(text), text=text)
    session.add(meta)
    session.commit()
    return info(meta) | {"sections": len(pieces)}


def info(meta: models.RegulationMeta) -> dict:
    return {"filename": meta.filename, "uploaded_at": meta.uploaded_at.isoformat(), "chars": meta.chars,
            "mode": meta.mode, "text": meta.text}
