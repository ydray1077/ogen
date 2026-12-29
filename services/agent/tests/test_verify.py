from data import CHUNKS
from verify import check

RETRIEVED = {c["chunk_id"]: c for c in CHUNKS}
TYPES = {"violence", "self_harm_concern"}


def test_verify_attaches_verbatim_quote():
    kept, dropped = check([{"kind": "must", "text": "ליידע את המנהל", "chunk_id": 101}], RETRIEVED)
    assert dropped == 0
    line = kept[0]
    assert line["quote"] == RETRIEVED[101]["text"]
    assert (line["circular_number"], line["section"], line["section_title"]) == ("418", "4.1", "יידוע")
    assert line["circular_title"].startswith("אובדנות")


def test_verify_drops_unknown_duplicate_and_badkind():
    lines = [
        {"kind": "must", "text": "a", "chunk_id": 101},
        {"kind": "must", "text": "a", "chunk_id": 101},            # the same line twice
        {"kind": "must", "text": "another duty in the same passage", "chunk_id": 101},   # a passage can list several
        {"kind": "recommended", "text": "same chunk other kind", "chunk_id": 101},
        {"kind": "maybe", "text": "bad kind", "chunk_id": 102},
        {"kind": "must", "text": "unknown", "chunk_id": 999},
        {"kind": "must", "text": "no id"},
        {"kind": "must", "text": "string id", "chunk_id": "102"},
    ]
    kept, dropped = check(lines, RETRIEVED)
    assert [(x["kind"], x["chunk_id"]) for x in kept] == [("must", 101), ("must", 101), ("recommended", 101)]
    assert dropped == 5


def test_a_chosen_section_is_not_refused_for_its_search_tags():
    """The section was chosen for this event. Tags are only for search: the procedure for a parent who hurt a student
    is tagged "other", and refusing it dropped every right step of a violence file."""
    kept, _ = check([{"kind": "must", "text": "x", "chunk_id": 104, "when": "now"},
                     {"kind": "must", "text": "y", "chunk_id": 104, "when": "someday"}], RETRIEVED)
    assert [(l["chunk_id"], l["when"]) for l in kept] == [(104, "now"), (104, None)]


def test_verify_empty_text_dropped():
    kept, dropped = check([{"kind": "must", "text": "  ", "chunk_id": 101}], RETRIEVED)
    assert kept == [] and dropped == 1


def test_verify_survives_malformed_lines():
    lines = ["not a dict", None, {"kind": "must", "text": 5, "chunk_id": 101},
             {"kind": "must", "text": "bool id", "chunk_id": True}, {"kind": "must", "text": "ok", "chunk_id": 101}]
    kept, dropped = check(lines, RETRIEVED)
    assert [x["text"] for x in kept] == ["ok"]
    assert dropped == 4


def test_highlights_are_verbatim_spans_of_the_quote():
    chunk = {"chunk_id": 1, "circular_number": "418", "circular_title": "t", "section": "4.1", "section_title": "s",
             "text": "א. יש ליידע את מנהל בית הספר,\nובהיעדרו - נציג מטעמו. ב. יש לתעד.", "tags": ["general"],
             "effective_date": "2022-07-31"}
    line = {"kind": "must", "text": "x", "chunk_id": 1,
            "basis": ["יש ליידע את מנהל בית הספר, ובהיעדרו - נציג מטעמו.", "משפט שלא קיים בסעיף", "יש לתעד."]}
    [kept], _ = check([line], {1: chunk})
    spans = [chunk["text"][a:b] for a, b in kept["highlights"]]
    assert spans == ["יש ליידע את מנהל בית הספר,\nובהיעדרו - נציג מטעמו.", "יש לתעד."]
    assert kept["effective_date"] == "2022-07-31"


def test_highlights_ignore_bad_basis():
    chunk = {"chunk_id": 1, "circular_number": "418", "circular_title": "t", "section": "4.1", "section_title": "s",
             "text": "יש לתעד.", "tags": ["general"]}
    for basis in (None, "יש לתעד.", [3, ""], ["תעד"] * 0):
        [kept], _ = check([{"kind": "must", "text": "x", "chunk_id": 1, "basis": basis}], {1: chunk})
        assert kept["highlights"] == []


def test_newer_circular_wins_a_declared_overlap():
    from verify import drop_superseded
    retrieved = {1: {"effective_date": "2014-06-10"}, 2: {"effective_date": "2022-08-08"},
                 3: {"effective_date": None}, 4: {"effective_date": "2022-08-08"}}
    lines = [{"chunk_id": 1, "text": "ישן"}, {"chunk_id": 2, "text": "חדש"}, {"chunk_id": 3, "text": "בלי תאריך"},
             {"chunk_id": 4, "text": "אותו תאריך"}]
    kept, removed = drop_superseded(lines, [[2, 1], [3, 2], [2, 4], [1, 99], "x", [1]], retrieved)
    assert [l["text"] for l in kept] == ["חדש", "בלי תאריך", "אותו תאריך"] and removed == 1


from verify import check_conflicts, check_school  # noqa: E402

REGS = {9501: {"chunk_id": 9501, "circular_number": "school-regulations", "circular_title": "תקנון בית הספר",
               "section": "1", "section_title": "פרק א", "text": "המחנך משוחח עם התלמיד ביום האירוע.",
               "tags": ["general"], "collection": "regulations", "publisher": "בית הספר"},
        9502: {"chunk_id": 9502, "circular_number": "school-regulations", "circular_title": "תקנון בית הספר",
               "section": "2", "section_title": "פרק ב", "text": "ההורים יעודכנו עד סוף השבוע בכל אירוע חריג.",
               "tags": ["general"], "collection": "regulations", "publisher": "בית הספר"}}
CIRC = {101: {"chunk_id": 101, "circular_number": "418", "circular_title": "אובדנות", "section": "4.1",
              "section_title": "יידוע", "text": "יש ליידע את ההורים באותו יום.", "tags": ["self_harm_concern"],
              "collection": "circulars", "publisher": "", "effective_date": "2022-07-31"}}
CONFLICT = {"school_chunk": 9502, "circular_chunk": 101, "note": "החוזר: באותו יום; התקנון: עד סוף השבוע",
            "school_basis": ["ההורים יעודכנו עד סוף השבוע"], "circular_basis": ["יש ליידע את ההורים באותו יום"]}


def test_conflict_needs_given_ids_and_gets_quotes():
    got = check_conflicts([CONFLICT, {**CONFLICT, "school_chunk": 101}, {**CONFLICT, "circular_chunk": 9501},
                           {**CONFLICT, "note": ""}, CONFLICT, "junk"], REGS, CIRC)
    assert len(got) == 1
    c = got[0]
    assert c["school"]["quote"] == REGS[9502]["text"] and c["circular"]["circular_number"] == "418"
    assert c["school"]["highlights"] == [[0, len("ההורים יעודכנו עד סוף השבוע")]]
    assert c["circular"]["effective_date"] == "2022-07-31"


def test_school_lines_cite_regulations_and_skip_conflicts():
    lines = [{"kind": "school", "text": "המחנך משוחח עם תלמיד א' היום", "chunk_id": 9501, "basis": ["המחנך משוחח עם התלמיד"]},
             {"kind": "school", "text": "לעדכן הורים עד סוף השבוע", "chunk_id": 9502},   # in a conflict
             {"kind": "school", "text": "שורה על חוזר", "chunk_id": 101},                 # not a regulation
             {"kind": "school", "text": "שוב", "chunk_id": 9501},                         # same section twice
             {"kind": "school", "text": "", "chunk_id": 9501}]
    kept, removed = check_school(lines, REGS, conflicted={9502})
    assert [l["chunk_id"] for l in kept] == [9501] and removed == 4
    assert kept[0]["kind"] == "school" and kept[0]["collection"] == "regulations" and kept[0]["highlights"]
