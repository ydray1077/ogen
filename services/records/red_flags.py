"""Red-flag rule: a fixed word list, no AI. See red_flags.yaml for the rules and the draft list."""
import os
import re
from pathlib import Path

import yaml

_HEB = "א-ת"
_PREFIXES = "והשבלכמ"
_NIQQUD = re.compile("[֑-ׇ]")
_PUNCT = re.compile(rf"[^\w\s{_HEB}]")

_FILE = Path(os.environ.get("RED_FLAGS_FILE", Path(__file__).with_name("red_flags.yaml")))
_CONFIG = yaml.safe_load(_FILE.read_text(encoding="utf-8"))


def _pattern(term: str) -> re.Pattern[str]:
    words = r"\s+".join(re.escape(w) for w in term.split())
    return re.compile(rf"(?<![{_HEB}])[{_PREFIXES}]{{0,3}}{words}(?![{_HEB}])")


_TERMS: list[tuple[str, re.Pattern[str]]] = [(t, _pattern(t)) for t in _CONFIG["terms"]]
_ALWAYS: frozenset[str] = frozenset(_CONFIG.get("always_flag_types", []))


def normalize(text: str) -> str:
    return _PUNCT.sub(" ", _NIQQUD.sub("", text))


def check(text: str, incident_type: str) -> list[str]:
    """Matched terms, plus 'type:<type>' for types that always flag. Empty list = no flag."""
    clean = normalize(text)
    found = [term for term, pat in _TERMS if pat.search(clean)]
    if incident_type in _ALWAYS:
        found.append(f"type:{incident_type}")
    return found
