"""How well the local model finds names the records do not hold. Nothing here leaves this machine.

    uv run python eval/run_names.py

missed: a marked name, or part of it, that the cloud model would still see.
false alarms: ordinary words replaced. The demo school's own texts are the larger check for these: apart from its
students, whose names are slots in the file, nobody is named there, so whatever is found is a mistake.
"""
import re
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from anonymize import _token_pattern, anonymize_file  # noqa: E402
from names import NameFinder  # noqa: E402

CASES = Path(__file__).with_name("names_cases.yaml")
DEMO = Path(__file__).resolve().parents[2] / "records" / "demo_school.yaml"
MARK = re.compile(r"\[\[(.+?)\]\]")
SLOT = re.compile(r"\{[A-Z](?:\.f|:([^|{}]*)\|[^|{}]*)?\}")      # a student's name, or a word in two genders


def known(data: dict) -> set[str]:
    full = [data["student"]["name"], *(s["name"] for s in data["others"]), *data["staff"]]
    return {p for n in full for p in (n, *n.split())}


def sent(data: dict, text: str, found: list[str]) -> str:
    """The text as the cloud model gets it."""
    entry = {"occurred_at": "", "kind": "session", "types": [], "description": text}
    file = {"student": data["student"], "incidents": [entry]}
    return anonymize_file(file, [data["student"], *data["others"]], data["staff"], found=found)[1]


def seen(name: str, text: str) -> bool:
    """Any word of the name still stands in the text, with or without prefix letters."""
    return any(re.search(rf"(?<![א-ת])[והשבלכמ]{{0,3}}{re.escape(w)}(?![א-ת])", text) for w in name.split())


def score(finder: NameFinder, cases: list[str], data: dict) -> dict:
    marked = missed = false = 0
    notes, times, roster = [], [], known(data)
    for case in cases:
        gold, text = set(MARK.findall(case)), MARK.sub(r"\1", case)
        t = time.monotonic()
        found = finder.find([text])
        times.append(time.monotonic() - t)
        out = sent(data, text, found)
        leaks = [g for g in gold if seen(g, out)]
        real = [re.compile(_token_pattern(n, is_name=True)) for n in roster | gold | {w for g in gold for w in g.split()}]
        extra = [f for f in found if not any(p.fullmatch(f) for p in real)]
        marked, missed, false = marked + len(gold), missed + len(leaks), false + len(extra)
        if leaks or extra:
            notes.append(f"  missed {leaks or '-'}  false {extra or '-'}  | {out.split(' | ', 2)[-1][:90]}")
    return {"marked": marked, "missed": missed, "false": false, "sec": sum(times) / len(times), "notes": notes}


def demo_texts() -> list[str]:
    fill = lambda m: "איתמר" if m.group(1) is None else m.group(1)  # noqa: E731
    out = []
    for scenario in yaml.safe_load(DEMO.read_text(encoding="utf-8"))["scenarios"]:
        for e in scenario["entries"]:
            out += [e["text"], *(step[2] for step in e.get("steps", []))]
    return [SLOT.sub(fill, t) for t in out]


def main() -> None:
    data = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    finder = NameFinder()
    for name in ("tune", "test", "more"):
        r = score(finder, data[name], data)
        print(f"{name}: found {r['marked'] - r['missed']}/{r['marked']}, false alarms {r['false']}, "
              f"{r['sec'] * 1000:.0f} ms a text", *r["notes"], sep="\n")
    student = re.compile(_token_pattern("איתמר", is_name=True))
    texts = demo_texts()
    wrong = [(f, t) for t in texts for f in finder.find([t]) if not all(student.fullmatch(w) for w in f.split())]
    print(f"demo school: {len(wrong)} false alarms in {len(texts)} texts", *(f"  {f} | {t[:80]}" for f, t in wrong), sep="\n")


if __name__ == "__main__":
    main()
