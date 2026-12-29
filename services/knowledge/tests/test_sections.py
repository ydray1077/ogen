"""The circulars' table of contents, and whole sections: what the plan chooses from, and what it then reads."""
from conftest import AGENT


def outline(client):
    r = client.get("/sections", headers=AGENT)
    assert r.status_code == 200
    return r.json()


def test_outline_lists_every_circular_section_once_without_its_text(client):
    rows = outline(client)
    keys = [(s["circular_number"], s["section"], s["section_title"]) for s in rows]
    assert len(set(keys)) == len(keys)
    assert ("111", "1.2", "נוהל טיפול") in keys and ("222", "4.1", "יידוע") in keys
    assert all("chunks" not in s and s["chars"] > 0 for s in rows)
    nohal = next(s for s in rows if s["section"] == "1.2")
    assert nohal["circular_title"] == "חוזר בדוי ראשון על אלימות" and nohal["effective_date"] == "2023-05-28"


def test_whole_sections_come_in_reading_order_with_every_chunk(client):
    rows = outline(client)
    a = next(s for s in rows if s["section"] == "1.2")
    b = next(s for s in rows if s["section"] == "4.1")
    got = client.get(f"/sections?ids={b['section_id']},{a['section_id']}", headers=AGENT).json()
    assert [s["section_id"] for s in got] == [b["section_id"], a["section_id"]]      # the order asked for
    chunks = got[1]["chunks"]
    assert chunks[0]["chunk_id"] == a["section_id"]
    assert sum(len(c["text"]) for c in chunks) == a["chars"]
    assert {c["section"] for c in chunks} == {"1.2"} and chunks[0]["tags"]


def test_a_subsection_names_its_chapter(client):
    import db
    import models
    with db.SessionLocal() as s:
        for section, title, n in (("7", "תלמידים בחינוך המיוחד", 900), ("7.3", "אירועי אלימות", 901)):
            s.add(models.ChunkRow(circular_number="222", section=section, section_title=title, ordinal=n,
                                  text="טקסט", tags=["violence"], embedding=[0.0] * models.EMBED_DIM))
        s.commit()
    by = {(s["circular_number"], s["section"]): s for s in outline(client)}
    assert by[("222", "7.3")]["chapter"] == "תלמידים בחינוך המיוחד"
    assert by[("222", "7")]["chapter"] == ""


def test_unknown_section_ids_are_skipped_and_bad_ones_refused(client):
    assert client.get("/sections?ids=999999", headers=AGENT).json() == []
    assert client.get("/sections?ids=abc", headers=AGENT).status_code == 422
    assert client.get("/sections").status_code == 401


def test_outline_holds_circulars_only(client):
    import db
    import models
    with db.SessionLocal() as s:
        s.add(models.CircularRow(number="P1", title="מדריך", label="", url="", collection="psychology"))
        s.flush()
        s.add(models.ChunkRow(circular_number="P1", collection="psychology", section="1", section_title="ויסות",
                              ordinal=0, text="טקסט", tags=[], embedding=[0.0] * models.EMBED_DIM))
        s.commit()
    assert "P1" not in {s["circular_number"] for s in outline(client)}
