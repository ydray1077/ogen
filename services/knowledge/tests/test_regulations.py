import base64
import io

import pypdfium2 as pdfium
import pytest
from docx import Document

import db
import regulations
from conftest import AGENT
from errors import ApiError
from fakes import FakeEmbedder


class FakeReader:
    def __init__(self, text="טקסט מתמונה: אסור להשאיר תלמיד לבד."):
        self.text, self.calls = text, []

    def read_image(self, data: bytes, fmt: str) -> str:
        self.calls.append(fmt)
        return self.text


def _pdf(text: str | None) -> bytes:
    """A one-page PDF; text=None makes a blank (scanned-like) page."""
    if text is None:
        doc = pdfium.PdfDocument.new()
        doc.new_page(200, 200)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 200] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % off for off in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return out


def _docx(paragraphs: list[str]) -> bytes:
    d = Document()
    for p in paragraphs:
        d.add_paragraph(p)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_extract_md():
    assert regulations.extract("t.md", "# תקנון\n\nסעיף 1".encode(), FakeReader()) == "# תקנון\n\nסעיף 1"


def test_extract_docx():
    text = regulations.extract("t.docx", _docx(["פרק א", "אסור לאחר"]), FakeReader())
    assert "פרק א" in text and "אסור לאחר" in text


def test_extract_pdf_text_page_without_reader():
    reader = FakeReader()
    text = regulations.extract("t.pdf", _pdf("Students must arrive on time to every lesson of the day"), reader)
    assert "arrive on time" in text
    assert reader.calls == []


def test_extract_pdf_scanned_page_goes_to_reader():
    reader = FakeReader()
    assert "אסור להשאיר" in regulations.extract("t.pdf", _pdf(None), reader)
    assert reader.calls == ["png"]


def test_extract_image_goes_to_reader():
    reader = FakeReader()
    assert "אסור להשאיר" in regulations.extract("scan.JPG", _png(20, 20), reader)
    assert reader.calls == ["jpeg"]


@pytest.mark.parametrize("name,code", [("old.doc", "DOC_NOT_SUPPORTED"), ("x.xlsx", "UNSUPPORTED_FORMAT")])
def test_extract_rejects(name, code):
    with pytest.raises(ApiError) as e:
        regulations.extract(name, b"x", FakeReader())
    assert e.value.status == 415 and e.value.code == code


def test_extract_no_text():
    with pytest.raises(ApiError) as e:
        regulations.extract("t.png", _png(20, 20), FakeReader(text="  "))
    assert e.value.code == "NO_TEXT"


def test_mode_boundary():
    assert regulations.mode_for("א" * 12000) == "full"
    assert regulations.mode_for("א" * 12001) == "search"


def _put(client, name="tak.md", text="פרק א: הורים יעודכנו עד סוף השבוע.\n\nפרק ב: אסור לאחר לשיעור."):
    return client.put("/regulations", headers=AGENT,
                      json={"filename": name, "content_b64": base64.b64encode(text.encode()).decode()})


def test_put_get_delete(client):
    assert client.get("/regulations", headers=AGENT).json()["error"]["code"] == "NO_REGULATIONS"
    r = _put(client)
    assert r.status_code == 200
    meta = r.json()
    assert meta["filename"] == "tak.md" and meta["mode"] == "full" and meta["chars"] > 0
    got = client.get("/regulations?sections=true", headers=AGENT).json()
    assert got["text"].startswith("פרק א")
    s = got["sections"][0]
    assert s["collection"] == "regulations" and s["circular_title"] == "תקנון בית הספר"
    assert s["text"] in got["text"]
    assert "sections" not in client.get("/regulations", headers=AGENT).json()
    assert client.delete("/regulations", headers=AGENT).status_code == 204
    assert client.get("/regulations", headers=AGENT).status_code == 404


def test_put_replaces_previous_sections(client):
    _put(client, text="ישן ישן ישן")
    _put(client, name="new.md", text="חדש חדש חדש")
    got = client.get("/regulations?sections=true", headers=AGENT).json()
    assert got["filename"] == "new.md"
    assert [s["text"] for s in got["sections"]] == ["חדש חדש חדש"]


def test_put_too_big_and_bad_base64(client, monkeypatch):
    monkeypatch.setattr(regulations, "MAX_BYTES", 10)
    assert _put(client).json()["error"]["code"] == "FILE_TOO_LARGE"
    r = client.put("/regulations", headers=AGENT, json={"filename": "a.md", "content_b64": "%%%"})
    assert r.status_code == 422


def test_search_regulations_only(client):
    _put(client, text="אלימות בהפסקה: המחנך מעדכן הורים עד סוף השבוע.")
    hits = client.post("/search", headers=AGENT, json={"query": "אלימות", "collection": "regulations"}).json()
    assert hits and all(h["collection"] == "regulations" for h in hits)
    circ = client.post("/search", headers=AGENT, json={"query": "אלימות", "types": ["violence"]}).json()
    assert all(h["collection"] == "circulars" for h in circ)


def test_store_long_text_is_search_mode(embedder):
    text = "\n\n".join(f"סעיף {i}: " + "מילה " * 200 for i in range(15))
    with db.SessionLocal() as s:
        meta = regulations.store(s, "long.md", text, FakeEmbedder())
    assert meta["mode"] == "search" and meta["sections"] > 1


def _png(w, h) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, format="PNG")
    return buf.getvalue()


class SizeReader(FakeReader):
    def read_image(self, data, fmt):
        from PIL import Image
        self.size = Image.open(io.BytesIO(data)).size
        return super().read_image(data, fmt)


def test_big_image_is_downscaled_before_reading():
    reader = SizeReader()
    regulations.extract("photo.png", _png(9000, 300), reader)
    assert max(reader.size) <= regulations.MAX_IMAGE_SIDE


def test_model_rejecting_the_image_is_bad_file_not_retry(client):
    class Rejecting:
        def read_image(self, data, fmt):
            err = Exception("bad image")
            err.response = {"Error": {"Code": "ValidationException"}}
            raise err
    from main import app
    app.state.reader = Rejecting()
    try:
        r = client.put("/regulations", headers=AGENT, json={"filename": "a.png", "content_b64": base64.b64encode(_png(10, 10)).decode()})
    finally:
        app.state.reader = None
    assert r.status_code == 422 and r.json()["error"]["code"] == "BAD_FILE"


def test_too_many_scanned_pages(monkeypatch):
    monkeypatch.setattr(regulations, "MAX_SCANNED_PAGES", 0)
    with pytest.raises(ApiError) as e:
        regulations.extract("t.pdf", _pdf(None), FakeReader())
    assert e.value.code == "TOO_MANY_SCANNED_PAGES"


def test_db_failure_is_not_reported_as_embeddings(client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("db down")
    monkeypatch.setattr(regulations, "remove", boom)
    with pytest.raises(RuntimeError):
        _put(client)


def test_sections_follow_the_chapters():
    text = "# תקנון\n\nמבוא קצר.\n\n## פרק 1: אלימות\n\n1.1 המחנך משוחח.\n\n## פרק 2: הורים\n\n2.1 ההורים יוזמנו."
    got = regulations.sections(text)
    assert [t for t, _ in got] == ["תקנון", "פרק 1: אלימות", "פרק 2: הורים"]
    assert all(piece in text for _, piece in got)
    assert "2.1 ההורים יוזמנו." in got[2][1] and "1.1" not in got[2][1]


def test_sections_without_headings_still_split():
    got = regulations.sections("שורה ראשונה\n\n" + "מילה " * 300)
    assert len(got) >= 2 and got[0][0] == "שורה ראשונה"


def test_sections_follow_numbered_clauses():
    text = "תקנון מקיף\nמבוא.\nסעיף א' - התנהגות\nאין לנהוג באלימות.\nסעיף ב' – טלפון נייד\nחל איסור להשתמש בטלפון."
    assert [t for t, _ in regulations.sections(text)] == ["תקנון מקיף", "סעיף א' - התנהגות", "סעיף ב' – טלפון נייד"]
