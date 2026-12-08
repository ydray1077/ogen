"""What the model reads about a student: incidents only, no names, no classes (spec NFR1b)."""
import re

TYPE_LABELS = {
    "violence": "אלימות", "harassment": "הטרדה", "threat": "איום", "verbal_abuse": "אלימות מילולית",
    "self_harm_concern": "חשש לפגיעה עצמית", "other": "אחר",
}
LETTERS = "אבגדהוזחטיכלמנסעפצקרשת"
_HEB = "א-ת"
_PREFIX = "[והשבלכמ]{0,3}"


def _word(w: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![{_HEB}]){_PREFIX}{re.escape(w)}(?![{_HEB}])")


def anonymize(file: dict, all_names: list[str]) -> tuple[str, dict[str, str]]:
    """Returns (text for the model, alias → real name). The file's own student is always "תלמיד א'"."""
    me = file["student"]["name"]
    names = [me] + [n for n in dict.fromkeys(all_names) if n != me]
    incidents = sorted(file["incidents"], key=lambda i: i["occurred_at"], reverse=True)
    lines = [f"{i['occurred_at'][:10]} | {', '.join(TYPE_LABELS.get(t, t) for t in i['types'])} | {i['description']}"
             for i in incidents]
    text = "\n".join(lines)

    # Aliases in order of first appearance (own student first).
    def first_pos(n: str) -> int:
        hits = [m.start() for w in (n, n.split()[0]) for m in [_word(w).search(text)] if m]
        return min(hits) if hits else -1

    order = [me] + sorted((n for n in names[1:] if first_pos(n) >= 0), key=first_pos)
    aliases: dict[str, str] = {}
    for idx, n in enumerate(order):
        alias = f"תלמיד {LETTERS[idx]}'"
        aliases[alias] = n
        text = _word(n).sub(alias, text)                 # full name first
        text = _word(n.split()[0]).sub(alias, text)      # then first name alone
    classes = {file["student"].get("class_name")} - {None, ""}
    for c in classes:
        text = re.sub(rf"(?:בכיתה\s+|כיתה\s+)?{re.escape(c)}", "בכיתה", text)
    return text, aliases
