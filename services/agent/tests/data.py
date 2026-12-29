"""Synthetic test data. Every person here is invented."""
STAFF = ["מיכל שגיא", "רונית לוי"]
STUDENTS = [
    {"id": 3, "name": "אורי ביטון", "class_name": "ח1", "level": None},
    {"id": 7, "name": "נועם פרץ", "class_name": "ח1", "level": None},
    {"id": 9, "name": "תמר דהן", "class_name": "ז2", "level": None},
]


def file_for(student_id=3, incidents=None):
    s = next(x for x in STUDENTS if x["id"] == student_id)
    return {
        "student": s,
        "incidents": incidents if incidents is not None else [
            {"id": 11, "version": 1, "occurred_at": "2026-12-01T09:00:00+00:00", "types": ["violence"],
             "description": "אורי ביטון דחף את נועם בהפסקה בכיתה ח1.", "red_flag": False, "my_role": "initiator",
             "participants": [{"student_id": 3, "name": "אורי ביטון", "role": "initiator"},
                              {"student_id": 7, "name": "נועם פרץ", "role": "target"}]},
            {"id": 12, "version": 1, "occurred_at": "2026-12-06T10:00:00+00:00",
             "types": ["verbal_abuse", "self_harm_concern"],
             "description": "אורי קילל את תמר דהן ואחר כך אמר שהוא רוצה למות.", "red_flag": True, "my_role": "initiator",
             "participants": [{"student_id": 3, "name": "אורי ביטון", "role": "initiator"},
                              {"student_id": 9, "name": "תמר דהן", "role": "target"}]},
        ],
        "assessments": [], "alerts": [],
    }


CHUNKS = [
    {"chunk_id": 101, "circular_number": "418", "circular_title": "אובדנות ילדים ובני נוער - מניעה והתערבות",
     "section": "4.1", "section_title": "יידוע", "text": "א. יש ליידע את מנהל בית הספר, ובהיעדרו - נציג מטעמו.",
     "tags": ["self_harm_concern"], "score": 0.9, "collection": "circulars", "publisher": ""},
    {"chunk_id": 102, "circular_number": "492", "circular_title": "אקלים חינוכי מיטבי",
     "section": "3.2", "section_title": "טיפול באירועי אלימות", "text": "יש לטפל בכל אירוע אלימות באופן מיידי.",
     "tags": ["violence"], "score": 0.8, "collection": "circulars", "publisher": ""},
    {"chunk_id": 103, "circular_number": "492", "circular_title": "אקלים חינוכי מיטבי",
     "section": "1.6", "section_title": "בעלי תפקידים", "text": "היועץ החינוכי שותף לתכנית.",
     "tags": ["general"], "score": 0.7, "collection": "circulars", "publisher": ""},
    {"chunk_id": 104, "circular_number": "443", "circular_title": "שימוש בסמים",
     "section": "2.1", "section_title": "כללי", "text": "סעיף על שימוש בחומרים.",
     "tags": ["other"], "score": 0.6, "collection": "circulars", "publisher": ""},
]

DATES = {"418": "2022-07-31", "492": "2023-05-28", "443": "2022-09-08"}
for _c in CHUNKS:
    _c["effective_date"] = DATES.get(_c["circular_number"])


PSYCH = [
    {"chunk_id": 9001, "collection": "psychology", "circular_number": "IL7", "publisher": "שפ\"י",
     "circular_title": "בוחרים בחיים", "section": "עמ' 12", "section_title": "בוחרים בחיים",
     "text": "כשתלמיד מביע מחשבות אובדניות: להקשיב, לא להתווכח ולא לבטל, ולהפנות ליועצת.", "tags": ["self_harm_concern"],
     "score": 0.7},
    {"chunk_id": 9002, "collection": "psychology", "circular_number": "INT13", "publisher": "Schott Foundation",
     "circular_title": "Restorative Practices", "section": "עמ' 4", "section_title": "Restorative Practices",
     "text": "Restorative conversations ask the student who caused harm what happened and how to repair it.",
     "tags": ["violence"], "score": 0.6},
]


REG_SECTIONS = [
    {"chunk_id": 9501, "circular_number": "school-regulations", "circular_title": "תקנון בית הספר",
     "section": "1", "section_title": "פרק א: אלימות", "text": "פרק א: אלימות. המחנך משוחח עם התלמיד המעורב ביום האירוע ומתעד ביומן הכיתה.",
     "tags": ["general"], "collection": "regulations", "publisher": "בית הספר", "effective_date": None},
    {"chunk_id": 9502, "circular_number": "school-regulations", "circular_title": "תקנון בית הספר",
     "section": "2", "section_title": "פרק ב: הורים", "text": "פרק ב: הורים. ההורים יעודכנו עד סוף השבוע בכל אירוע חריג.",
     "tags": ["general"], "collection": "regulations", "publisher": "בית הספר", "effective_date": None},
]


def regulations(mode="full", sections=None):
    return {"filename": "tak.md", "uploaded_at": "2026-12-11T10:00:00+00:00", "chars": 150, "mode": mode,
            "text": "...", "sections": REG_SECTIONS if sections is None else sections}


def outline(chunks=None):
    """The circulars' table of contents, as knowledge gives it: here every section is one chunk."""
    return [{"section_id": c["chunk_id"], "chapter": "", "chars": len(c["text"]),
             **{k: c[k] for k in ("circular_number", "circular_title", "effective_date", "section", "section_title")}}
            for c in (CHUNKS if chunks is None else chunks)]


def whole(ids, chunks=None):
    by_id = {c["chunk_id"]: c for c in (CHUNKS if chunks is None else chunks)}
    return [{**s, "chunks": [by_id[s["section_id"]]]} for i in ids for s in outline(chunks) if s["section_id"] == i]
