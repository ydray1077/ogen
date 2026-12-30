"""Names the records do not hold (nicknames, parents, therapists), found in staff's free text by a small model that
runs on our own machine, so the text is read here before anything goes to the cloud model.

The model only points at names. Code keeps a name only if the text really contains it, and anonymize.py replaces it.
Each text is read once: the file is read again on every new entry, and its older entries do not change."""
import json
import re
from functools import lru_cache
from pathlib import Path

import httpx

from anonymize import _token_pattern
from errors import ApiError

PROMPT = (Path(__file__).parent / "skills" / "find-names.md").read_text(encoding="utf-8").strip()
SCHEMA = {"type": "object", "properties": {"names": {"type": "array", "items": {"type": "string"}}}, "required": ["names"]}
TITLE = re.compile(r"^(?:ד\"ר|ד״ר|פרופ'|עו\"ד|עו״ד|גב'|גברת|מר|הרב|הרבנית|סבא|סבתא|אבא|אמא|דוד|דודה)\s+")
# Words the model sometimes returns as if they were names: who someone is, and the verbs these notes are full of.
NOT_NAMES = set("""אבא אב אביו אביה אמא אם אמו אמה אח אחיו אחיה אחים אחות אחותו אחותה סבא סבתא דוד דודה הורים הורה הוריו הוריה
    יועצת מחנך מחנכת מנהל מנהלת מורה פסיכולוג פסיכולוגית מטפל מטפלת מאמן מדריך חבר חברה שכן ילד ילדה תלמיד תלמידה אדם
    הוא היא הם של סיפר סיפרה אמר אמרה פנה פנתה ביקש ביקשה פוטר פוטרה הגיע הגיעה טופל טופלה פרודים גרושים""".split()) | {"איש צוות"}
# Never replaced, whatever the model says: hiding one of these would hide a danger from the assessment.
DANGER = {"סכין", "אולר", "אקדח", "רובה", "נשק", "כדורים", "תרופות", "סם", "סמים", "אלכוהול", "חבל", "דם", "מוות"}
ORDINARY = re.compile("|".join(_token_pattern(w, is_name=True).replace("?P<pre>", "?:") for w in NOT_NAMES | DANGER))


def clean(found, text: str) -> list[str]:
    """What the model returned, less anything that is not a name written in this text."""
    out = []
    for raw in found:
        name = TITLE.sub("", " ".join(raw.split())).strip(" .,:;!?\"")
        if len(name) < 2 or ORDINARY.fullmatch(name) or any(ch.isdigit() for ch in name):
            continue
        if re.search(_token_pattern(name, is_name=True), text):     # as a word of its own: "טל" is not in "טלפון"
            out.append(name)
    return list(dict.fromkeys(out))


class NameFinder:
    def __init__(self, base: str, model: str, timeout: float = 150.0):
        self.url, self.model, self.timeout = f"{base.rstrip('/')}/api/chat", model, timeout
        self._read = lru_cache(maxsize=5000)(self._ask)

    def find(self, texts: list[str]) -> list[str]:
        """Every name in any of the texts. Raises if the model does not answer: text nobody checked is never sent on."""
        return list(dict.fromkeys(n for t in texts if t.strip() for n in self._read(t.strip())))

    def _ask(self, text: str) -> tuple[str, ...]:
        body = {"model": self.model, "stream": False, "think": False, "format": SCHEMA, "keep_alive": -1,
                "options": {"temperature": 0, "num_predict": 500, "num_ctx": 8192},
                "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}]}
        try:
            r = httpx.post(self.url, json=body, timeout=self.timeout)
            r.raise_for_status()
            return tuple(clean(json.loads(r.json()["message"]["content"])["names"], text))
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as e:
            raise ApiError(503, "NAMES_UNAVAILABLE", "The local name finder did not answer") from e
