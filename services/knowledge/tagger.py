"""Incident-type tags for each chunk, so a plan only cites sections about the incident's types."""
import json
from typing import Protocol

from config import TAG_MODEL

ALLOWED = ("violence", "harassment", "threat", "verbal_abuse", "self_harm_concern", "other")

PROMPT = """אתה מסווג סעיפים מחוזרי מנכ"ל של משרד החינוך.
החזר JSON בלבד בצורה {"tags": [...]} עם אפס או יותר מהתגיות הבאות, רק אם הסעיף עוסק בהן ישירות:
violence = אלימות פיזית בין תלמידים או כלפי צוות
harassment = הטרדה, לרבות הטרדה מינית ופגיעה מינית
threat = איומים
verbal_abuse = אלימות מילולית, קללות, השפלה, חרם
self_harm_concern = אובדנות, פגיעה עצמית, מצוקה רגשית קשה
other = נושאים אחרים שעשויים לחייב טיפול: אלימות במשפחה, שימוש בחומרים, היעדרויות, דיווח על עבירה
אם הסעיף כללי (נהלים, תפקידים, מבוא) החזר רשימה ריקה."""


class Tagger(Protocol):
    def tags(self, text: str, title: str) -> list[str]: ...


class HaikuTagger:
    def __init__(self, client):
        self.client = client

    def tags(self, text, title):
        resp = self.client.converse(
            modelId=TAG_MODEL,
            system=[{"text": PROMPT}],
            messages=[{"role": "user", "content": [{"text": f"כותרת: {title}\n\n{text}"}]}],
            inferenceConfig={"maxTokens": 1000},  # these models reject `temperature`
        )
        # The answer may start with a reasoning block; take the text blocks only.
        raw = "".join(b.get("text", "") for b in resp["output"]["message"]["content"] if isinstance(b, dict))
        try:
            got = json.loads(raw[raw.index("{"):raw.rindex("}") + 1]).get("tags", [])
        except (ValueError, AttributeError):
            got = []
        tags = sorted({t for t in got if t in ALLOWED})
        return tags or ["general"]
