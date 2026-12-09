from data import CHUNKS
from verify import check

RETRIEVED = {c["chunk_id"]: c for c in CHUNKS}
TYPES = {"violence", "self_harm_concern"}


def test_verify_attaches_verbatim_quote():
    kept, dropped = check([{"kind": "must", "text": "ליידע את המנהל", "chunk_id": 101}], RETRIEVED, TYPES)
    assert dropped == 0
    line = kept[0]
    assert line["quote"] == RETRIEVED[101]["text"]
    assert (line["circular_number"], line["section"], line["section_title"]) == ("418", "4.1", "יידוע")
    assert line["circular_title"].startswith("אובדנות")


def test_verify_drops_unknown_duplicate_badkind_and_offtype():
    lines = [
        {"kind": "must", "text": "a", "chunk_id": 101},
        {"kind": "must", "text": "dup", "chunk_id": 101},          # duplicate in same kind
        {"kind": "recommended", "text": "same chunk other kind", "chunk_id": 101},  # allowed
        {"kind": "maybe", "text": "bad kind", "chunk_id": 102},
        {"kind": "must", "text": "unknown", "chunk_id": 999},
        {"kind": "must_not", "text": "off type", "chunk_id": 104},  # tagged other only
        {"kind": "must", "text": "general ok", "chunk_id": 103},
        {"kind": "must", "text": "no id"},
        {"kind": "must", "text": "string id", "chunk_id": "102"},
    ]
    kept, dropped = check(lines, RETRIEVED, TYPES)
    assert [(x["kind"], x["chunk_id"]) for x in kept] == [("must", 101), ("recommended", 101), ("must", 103)]
    assert dropped == 6


def test_verify_empty_text_dropped():
    kept, dropped = check([{"kind": "must", "text": "  ", "chunk_id": 101}], RETRIEVED, TYPES)
    assert kept == [] and dropped == 1


def test_verify_survives_malformed_lines():
    lines = ["not a dict", None, {"kind": "must", "text": 5, "chunk_id": 101},
             {"kind": "must", "text": "bool id", "chunk_id": True}, {"kind": "must", "text": "ok", "chunk_id": 101}]
    kept, dropped = check(lines, RETRIEVED, TYPES)
    assert [x["text"] for x in kept] == ["ok"]
    assert dropped == 4
