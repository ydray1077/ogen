from anonymize import anonymize, anonymize_file
from data import STAFF, STUDENTS, file_for

INC = lambda desc: {"id": 1, "version": 1, "occurred_at": "2026-12-01T09:00:00+00:00", "types": ["violence"],
                    "description": desc, "red_flag": False, "my_role": None}


def anon(desc, me="דני כהן", others=("דני לוי", "טל אברהם", "רון ישראלי"), classes=("ח1", "ז2", "ט1"), staff=()):
    students = [{"name": me, "class_name": classes[0]}] + [
        {"name": n, "class_name": classes[i % len(classes)]} for i, n in enumerate(others, start=1)]
    f = {"student": {"id": 1, **students[0]}, "incidents": [INC(desc)]}
    return anonymize(f, students, list(staff))


def test_shared_first_name_does_not_relabel_other_student():
    text, aliases = anon("דני לוי היכה את דני כהן")
    assert text.endswith("תלמיד ב' היכה את תלמיד א'")
    assert aliases == {"תלמיד א'": "דני כהן", "תלמיד ב'": "דני לוי"}
    assert "לוי" not in text and "כהן" not in text


def test_ambiguous_first_name_alone_becomes_neutral():
    text, _ = anon("דני צעק בהפסקה")
    assert "דני" not in text
    assert "תלמיד צעק" in text


def test_unique_surname_alone_is_replaced():
    text, _ = anon("כהן הרביץ ללוי")
    assert text.endswith("תלמיד א' הרביץ לתלמיד ב'")


def test_unique_first_name_alone_gets_alias():
    text, _ = anon("רון דחף את דני כהן")
    assert text.endswith("תלמיד ב' דחף את תלמיד א'")


def test_every_class_removed_with_boundaries():
    text, _ = anon("הגיע מכיתה ז2 לכיתה ח1, ושאל על ט10 ועל ז2")
    for c in ("ז2", "ח1"):
        assert c not in text
    assert "ט10" in text  # not a class, must not be touched
    assert "מכיתה" in text and "לכיתה" in text


def test_short_name_not_matched_inside_words():
    text, _ = anon("המורה ביטלה את הטיול, טל בכה", others=("טל אברהם",))
    assert "ביטלה" in text
    assert "טל בכה" not in text


def test_staff_names_replaced():
    text, _ = anon("המורה מיכל כהן הפרידה ביניהם", staff=("מיכל כהן",))
    assert "מיכל" not in text and "כהן" not in text
    assert "איש צוות" in text


def test_shared_surname_between_staff_and_student_is_neutral():
    text, _ = anon("כהן הגיע", staff=("מיכל כהן",))
    assert "כהן" not in text


def test_types_and_order_newest_first():
    text, _ = anonymize(file_for(3), [{"name": s["name"], "class_name": s["class_name"]} for s in STUDENTS], STAFF)
    first, second = [line for line in text.strip().split("\n") if not line.startswith("  ")][:2]
    assert "2026-12-06" in first and "אלימות מילולית" in first and "חשש לפגיעה עצמית" in first
    assert "2026-12-01" in second
    for s in STUDENTS:
        for part in s["name"].split():
            assert part not in text


def test_empty_name_ignored():
    text, _ = anon("שקט", others=("", "רון ישראלי"))
    assert "שקט" in text


def test_session_line_is_marked_session_not_types():
    f = file_for(3, incidents=[{"id": 1, "kind": "session", "version": 1, "occurred_at": "2026-12-02T09:00:00+00:00",
                                "types": [], "description": "שיחה שבועית, אמר שקשה לו", "red_flag": False, "my_role": None}])
    text, _ = anonymize(f, [{"name": s["name"], "class_name": s["class_name"]} for s in STUDENTS], STAFF)
    assert "| שיחה |" in text


def test_alias_follows_gender():
    students = [{"name": "דני כהן", "class_name": "ח1", "gender": "male"},
                {"name": "רותם לוי", "class_name": "ח1", "gender": "female"},
                {"name": "שי פרץ", "class_name": "ח1", "gender": "other"}]
    f = {"student": {"id": 1, **students[1]}, "incidents": [INC("רותם לוי דחפה את דני כהן ואת שי פרץ")]}
    text, aliases = anonymize(f, students, [])
    assert text.endswith("תלמידה א' דחפה את תלמיד ב' ואת תלמיד/ה ג'")
    assert aliases == {"תלמידה א'": "רותם לוי", "תלמיד ב'": "דני כהן", "תלמיד/ה ג'": "שי פרץ"}


def _with_steps(steps, with_steps=True, staff=("נועה ברק",)):
    students = [{"name": "דני כהן", "class_name": "ח1"}]
    inc = {**INC("דני כהן קילל"), "steps": steps}
    return anonymize({"student": {"id": 1, **students[0]}, "incidents": [inc]}, students, list(staff),
                     with_steps=with_steps)[0]


def test_steps_in_text_only_when_asked():
    steps = [{"text": "שיחה עם ההורים", "taken_on": "2026-12-02", "author_name": "נועה ברק"}]
    assert "צעדים שננקטו: 2026-12-02 שיחה עם ההורים" in _with_steps(steps)
    assert "צעדים שננקטו" not in _with_steps(steps, with_steps=False)


def test_step_staff_names_anonymized():
    text = _with_steps([{"text": "נועה ברק שוחחה עם דני כהן", "taken_on": "2026-12-02", "author_name": "נועה ברק"}])
    assert "נועה" not in text and "דני" not in text and "שוחחה עם תלמיד א'" in text


def test_no_steps_says_none():
    assert "צעדים שננקטו: אין" in _with_steps([])


def test_missing_steps_key_is_none():
    students = [{"name": "דני כהן", "class_name": "ח1"}]
    text, _ = anonymize({"student": {"id": 1, **students[0]}, "incidents": [INC("קילל")]}, students, [],
                        with_steps=True)
    assert "צעדים שננקטו: אין" in text


def test_multiline_step_stays_on_its_entry():
    text = _with_steps([{"text": "שורה א\nשורה ב", "taken_on": "2026-12-02", "author_name": "x"}])
    assert "שורה א שורה ב" in text


def _roles_text(parts, kind="incident"):
    students = [{"name": "דני כהן", "class_name": "ח1"}, {"name": "טל אברהם", "class_name": "ח1"}]
    inc = {**INC("קילל את דני כהן"), "kind": kind, "participants": parts}
    f = {"student": {"id": 1, **students[0]}, "incidents": [inc]}
    return anonymize(f, students, [])[0]


def test_roles_line_anonymized():
    text = _roles_text([{"student_id": 1, "name": "דני כהן", "role": "target"},
                        {"student_id": 2, "name": "טל אברהם", "role": "initiator"}])
    assert "מעורבים: תלמיד א' (נפגע/ת), תלמיד ב' (פוגע/ת)" in text
    assert "דני" not in text and "טל" not in text


def test_roles_line_unmarked():
    text = _roles_text([{"student_id": 1, "name": "דני כהן", "role": None}])
    assert "מעורבים: תלמיד א' (לא סומן)" in text


def test_no_roles_line_for_session():
    assert "מעורבים" not in _roles_text([{"student_id": 1, "name": "דני כהן", "role": None}], kind="session")


def _found(desc, found, others=("טל אברהם",)):
    students = [{"name": "דני כהן", "class_name": "ח1"}] + [{"name": n, "class_name": "ח1"} for n in others]
    _, text, aliases = anonymize_file({"student": {"id": 1, **students[0]}, "incidents": [INC(desc)]}, students, [],
                                      found=found)
    return text.split(" | ", 2)[-1], aliases


def test_found_names_become_people():
    text, aliases = _found("האב יוסי מזרחי דיבר עם דני. יוסי מזרחי כעס על רוני.", ["יוסי מזרחי", "רוני"])
    assert text == "האב אדם 1 דיבר עם תלמיד א'. אדם 1 כעס על אדם 2."
    assert aliases == {"תלמיד א'": "דני כהן", "אדם 1": "יוסי מזרחי", "אדם 2": "רוני"}


def test_a_parent_with_the_students_surname_is_not_the_student():
    assert _found("האם, רחל כהן, התקשרה", ["רחל כהן"])[0] == "האם, אדם 1, התקשרה"


def test_a_found_name_the_records_hold_keeps_its_alias_and_allows_prefixes():
    assert _found("נתן מכה לטל", [])[0] == "נתן מכה לטל"          # two letters after a prefix: too risky to guess
    assert _found("נתן מכה לטל", ["לטל"])[0] == "נתן מכה לתלמיד ב'"
    assert _found("אמר לדני שטל בכה", ["לדני שטל"])[0] == "אמר לתלמיד א' שתלמיד ב' בכה"
    assert _found("נולדה לדני אחות", ["לדני"])[0] == "נולדה לתלמיד א' אחות"
