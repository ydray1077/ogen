"""Measure a local model on finding names the records do not hold. Nothing here leaves this machine.

    uv run python eval/run_names.py                          # NAMES_MODEL at NAMES_URL, on the "test" cases
    uv run python eval/run_names.py --set tune gemma3-4b     # another set, other models

missed: a marked name (or part of it) that the cloud model would still see. That is the number that matters.
false alarms: words replaced although nobody marked them. They cost a little context, not privacy.
"""
import argparse
import os
import re
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from anonymize import anonymize_file  # noqa: E402
from names import NameFinder  # noqa: E402

CASES = Path(__file__).with_name("names_cases.yaml")
MARK = re.compile(r"\[\[(.+?)\]\]")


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
        extra = [f for f in found if f not in roster and not any(w in g.split() for g in gold for w in f.split())]
        marked, missed, false = marked + len(gold), missed + len(leaks), false + len(extra)
        if leaks or extra:
            notes.append(f"  missed {leaks or '-'}  false {extra or '-'}  | {out.split(' | ', 2)[-1][:90]}")
    return {"marked": marked, "missed": missed, "false": false, "sec": sum(times) / len(times), "notes": notes}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--set", choices=("tune", "test"), default="test")
    p.add_argument("models", nargs="*", default=[os.environ.get("NAMES_MODEL", "")])
    a = p.parse_args()
    data = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    for model in a.models:
        finder = NameFinder(os.environ.get("NAMES_URL", "http://127.0.0.1:11434"), model)
        finder.find(["בדיקה"])      # loads the model, so its load time is not counted
        r = score(finder, data[a.set], data)
        print(f"{model}: found {r['marked'] - r['missed']}/{r['marked']}, false alarms {r['false']}, "
              f"{r['sec']:.1f} s a text", *r["notes"], sep="\n", flush=True)


if __name__ == "__main__":
    main()
