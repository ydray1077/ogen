"""What the model reads about a student: incidents only — no student names, no staff names, no classes (NFR1b).

Rules, in one pass over the text (so a replacement is never matched again):
- Full names of every student and staff member, longest first.
- A first name or surname alone is replaced only when exactly one known person has it; otherwise it becomes
  a neutral word ("תלמיד", "איש צוות" or "אדם"), never someone else's alias.
- Students get aliases "תלמיד א'", "תלמידה ב'", "תלמיד/ה ג'" (by the student's gender)… The file's own student is always "תלמיד א'"; the others follow
  their first appearance. Staff become "איש צוות".
- Hebrew one-letter prefixes (ו ה ש ב ל כ מ) are allowed before names of 3+ letters only, so "טל" never
  matches inside "בטל".
- Every class name is removed, with letter/digit boundaries ("ט1" never touches "ט10").
- Names the records do not hold, when a name finder read the text (names.py), become "אדם 1", "אדם 2"… A name it
  found is surely a name here, so prefixes are allowed before it at any length ("לטל").
"""
import re
from collections import defaultdict

TYPE_LABELS = {
    "violence": "אלימות", "harassment": "הטרדה", "threat": "איום", "verbal_abuse": "אלימות מילולית",
    "self_harm_concern": "חשש לפגיעה עצמית", "other": "אחר",
}
ROLE_LABELS = {"initiator": "פוגע/ת", "target": "נפגע/ת", "witness": "עד/ה", "involved": "מעורב/ת"}
UNMARKED = "לא סומן"
ALIAS_WORD = {"female": "תלמידה", "other": "תלמיד/ה"}   # anything else → "תלמיד"
LETTERS = "אבגדהוזחטיכלמנסעפצקרשת"
STAFF_WORD = "איש צוות"
PERSON_WORD = "אדם"
_EDGE = "א-ת0-9"


def _token_pattern(token: str, is_name: bool = False) -> str:
    prefix = "[והשבלכמ]{0,3}" if is_name or len(token.replace(" ", "")) >= 3 else ""
    return rf"(?<![{_EDGE}])(?P<pre>{prefix}){re.escape(token)}(?![{_EDGE}])"


def _steps_line(i: dict) -> str:
    steps = i.get("steps") or []
    done = "; ".join(f"{s.get('taken_on', '')} {' '.join(str(s.get('text', '')).split())}" for s in steps)
    return f"\n  צעדים שננקטו: {done or 'אין'}"


def _roles_line(i: dict) -> str:
    """Who did what, as the staff marked it. Built from real names, so it is anonymized with the rest."""
    if i.get("kind") == "session" or not i.get("participants"):
        return ""
    people = ", ".join(f"{p['name']} ({ROLE_LABELS.get(p.get('role'), UNMARKED)})" for p in i["participants"])
    return f"\n  מעורבים: {people}"


_SPLIT = "\n\x00\n"   # between the background and the entries; a NUL never appears in stored text


def anonymize(file: dict, students: list[dict], staff_names: list[str],
              with_steps: bool = False) -> tuple[str, dict[str, str]]:
    """The entries only: (text for the model, alias → real student name)."""
    _, text, aliases = anonymize_file({**file, "background": None}, students, staff_names, with_steps)
    return text, aliases


def anonymize_file(file: dict, students: list[dict], staff_names: list[str], with_steps: bool = False,
                   found: list[str] | tuple = ()) -> tuple[str, str, dict[str, str]]:
    """Returns (personal background, entries, alias → real student name). Both texts go through one pass, so a
    student has the same alias in both. with_steps adds each entry's treatment steps under it (the plan reads
    them; the risk assessment does not). found: names read out of the text itself, by the name finder."""
    me = file["student"]["name"].strip()
    student_names = [me] + [n for n in dict.fromkeys(s["name"].strip() for s in students) if n and n != me]
    staff = [n for n in dict.fromkeys(x.strip() for x in staff_names) if n and n not in student_names]

    incidents = sorted(file["incidents"], key=lambda i: i["occurred_at"], reverse=True)
    def label(i: dict) -> str:
        if i.get("kind") == "session":
            return "שיחה"
        return ", ".join(TYPE_LABELS.get(t, t) for t in i["types"])

    text = "\n".join(f"{i['occurred_at'][:10]} | {label(i)} | {i['description']}" + _roles_line(i)
                     + (_steps_line(i) if with_steps else "") for i in incidents)
    background = ((file.get("background") or {}).get("text") or "").replace("\x00", "").strip()
    text = background + _SPLIT + text

    # Who owns each token (full name, first name, surname).
    owners: dict[str, set[tuple[str, str]]] = defaultdict(set)   # token -> {(kind, full name)}
    for kind, names in (("student", student_names), ("staff", staff)):
        for n in names:
            parts = n.split()
            owners[n].add((kind, n))
            if len(parts) > 1:
                for p in (parts[0], parts[-1]):
                    owners[p].add((kind, n))
    sure: set[str] = set()                       # tokens the finder saw as names, so prefixes are safe before them
    known = list(owners)
    for n in found:
        held = {t for t in known if re.fullmatch(_token_pattern(t, is_name=True), n)}
        each = [{t for t in known if re.fullmatch(_token_pattern(t, is_name=True), w)} for w in n.split()]
        if not held and all(each):               # "לדני שרוני": two known names side by side, not one new person
            held = set().union(*each)
        sure |= held or {n}                      # a name the records do hold keeps its own alias, also as "לדני"
        if not held:
            owners[n].add(("person", n))

    def pattern(token: str) -> str:
        return _token_pattern(token, is_name=token in sure)

    # Student aliases: own student first, then by first appearance of any of their unambiguous tokens.
    def first_seen(name: str) -> int:
        tokens = [t for t, o in owners.items() if o == {("student", name)} or t == name]
        hits = [m.start() for t in tokens for m in [re.search(pattern(t), text)] if m]
        return min(hits) if hits else -1

    order = [me] + sorted((n for n in student_names[1:] if first_seen(n) >= 0), key=first_seen)
    # The alias carries grammatical gender so the model writes correct Hebrew about each child.
    genders = {s["name"].strip(): s.get("gender") for s in [file["student"], *students]}
    alias = {n: f"{ALIAS_WORD.get(genders.get(n), 'תלמיד')} {LETTERS[i]}'" for i, n in enumerate(order)}
    people = {n: f"{PERSON_WORD} {i}" for i, n in enumerate((n for n, o in owners.items() if ("person", n) in o), start=1)}

    def replacement(token: str) -> str:
        o = owners[token]
        if len(o) == 1:
            kind, name = next(iter(o))
            if kind == "person":
                return people[name]
            return alias.get(name, "תלמיד") if kind == "student" else STAFF_WORD
        kinds = {k for k, _ in o}
        return "תלמיד" if kinds == {"student"} else STAFF_WORD if kinds == {"staff"} else PERSON_WORD

    tokens = sorted(owners, key=len, reverse=True)
    if tokens:
        big = re.compile("|".join(f"(?:{pattern(t)})".replace("?P<pre>", f"?P<pre{i}>")
                                  for i, t in enumerate(tokens)))

        def sub(m: re.Match) -> str:
            i = next(k for k, v in enumerate(m.groups()) if v is not None)
            return m.group(0)[:len(m.group(i + 1))] + replacement(tokens[i])

        text = big.sub(sub, text)

    for c in sorted({s.get("class_name") or "" for s in students} - {""}, key=len, reverse=True):
        c_re = re.escape(c)
        text = re.sub(rf"(?<![{_EDGE}])([בלמ]?כיתה)\s+{c_re}(?![{_EDGE}])", r"\1", text)
        text = re.sub(rf"(?<![{_EDGE}]){c_re}(?![{_EDGE}])", "כיתה", text)
    background, _, entries = text.partition(_SPLIT)
    return background, entries, {a: n for n, a in (alias | people).items()}
