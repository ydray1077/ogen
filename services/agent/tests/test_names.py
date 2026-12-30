import pytest

import names
from names import MODEL, NameFinder, names_in

needs_model = pytest.mark.skipif(not (MODEL / "model.onnx").exists(), reason="run get_names_model.py first")


@pytest.fixture(scope="module")
def finder():
    return NameFinder()


def marked(text, *parts):
    """(start, end, label) as the model gives them."""
    return [(text.index(p), text.index(p) + len(p), label) for p, label in parts]


def test_a_full_name_is_one_and_the_next_person_starts_a_new_one():
    text = "רחל כהן יוסי בן דוד"
    got = names_in(text, marked(text, ("רחל", "B-FIRST_NAME"), ("כהן", "B-LAST_NAME"), ("יוסי", "B-FIRST_NAME"),
                                ("בן", "B-LAST_NAME"), ("דוד", "I-LAST_NAME")))
    assert got == ["רחל כהן", "יוסי בן דוד"]


def test_two_people_joined_by_and_stay_two():
    text = "דני ורוני רבו"
    assert names_in(text, marked(text, ("דני", "B-FIRST_NAME"), ("ורוני", "I-LAST_NAME"))) == ["דני", "ורוני"]


def test_part_of_a_word_marks_the_whole_word():
    text = "קוראים לו דניאלוש."
    assert names_in(text, marked(text, ("דניאל", "B-FIRST_NAME"))) == ["דניאלוש"]


@needs_model
def test_finds_nicknames_parents_and_therapists(finder):
    assert finder.find(["דנוש אמר שלא ישן.", "האם, רחל כהן, הגיעה.", "הופנה לד\"ר שרה גולן."]) == [
        "דנוש", "רחל כהן", "שרה גולן"]


@needs_model
def test_ordinary_notes_have_no_names(finder):
    assert finder.find(["האור בכיתה כבה והילדים צעקו.", "הייתה תקווה שהחג ישפר את מצב הרוח.", "", "   "]) == []


@needs_model
def test_a_long_text_is_read_to_its_end(finder):
    text = "שיחת מעקב רגילה בלי שום דבר חריג. " * 140 + "בסוף סיפר על טטיאנה."
    assert len(text) > 4500 and finder.find([text]) == ["טטיאנה"]


@needs_model
def test_a_word_of_danger_is_never_hidden(finder, monkeypatch):
    monkeypatch.setattr(names, "names_in", lambda text, labelled: ["אולר", "הסכין", "קווין"])
    assert finder.find(["x"]) == ["קווין"]
