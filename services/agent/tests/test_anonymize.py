from anonymize import anonymize
from data import STUDENTS, file_for


def test_anonymize_replaces_names_and_class():
    text, aliases = anonymize(file_for(3), [s["name"] for s in STUDENTS])
    for s in STUDENTS:
        assert s["name"] not in text
        assert s["name"].split()[0] not in text
    assert "ח1" not in text and "ז2" not in text
    assert "תלמיד א'" in text
    assert aliases["תלמיד א'"] == "אורי ביטון"


def test_anonymize_other_students_get_next_letters():
    text, aliases = anonymize(file_for(3), [s["name"] for s in STUDENTS])
    assert set(aliases.values()) == {"אורי ביטון", "נועם פרץ", "תמר דהן"}
    assert "תלמיד ב'" in text and "תלמיד ג'" in text


def test_anonymize_keeps_order_newest_first_and_types():
    text, _ = anonymize(file_for(3), [s["name"] for s in STUDENTS])
    first, second = text.strip().split("\n")[:2]
    assert "2026-12-06" in first and "אלימות מילולית" in first and "חשש לפגיעה עצמית" in first
    assert "2026-12-01" in second


def test_anonymize_name_with_prefix():
    f = file_for(3, incidents=[{"id": 1, "version": 1, "occurred_at": "2026-12-01T09:00:00+00:00",
                                "types": ["violence"], "description": "המורה דיבר עם ולנועם אחר כך", "red_flag": False,
                                "my_role": None}])
    text, _ = anonymize(f, [s["name"] for s in STUDENTS])
    assert "נועם" not in text
