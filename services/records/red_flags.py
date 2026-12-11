"""Red-flag rule: a fixed word list, no AI. See red_flags.yaml for the rules and the draft list."""
import os
import re
from pathlib import Path

import yaml

_HEB = "\u05D0-\u05EA"
_PREFIXES = "והשבלכמ"
# Hebrew punctuation that separates words: maqaf, paseq, sof pasuq, nun hafukha.
_HEB_PUNCT = re.compile("[\u05BE\u05C0\u05C3\u05C6]")
# Combining marks only (niqqud and cantillation), not the punctuation above.
_NIQQUD = re.compile("[\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7]")
# Invisible characters that can sit inside a word: zero-width, bidi marks, soft hyphen.
_INVISIBLE = re.compile("[\u200B-\u200F\u00AD\u2060\uFEFF]")
_PUNCT = re.compile(rf"[^\w\s{_HEB}]")

_FILE = Path(os.environ.get("RED_FLAGS_FILE", Path(__file__).with_name("red_flags.yaml")))
_CONFIG = yaml.safe_load(_FILE.read_text(encoding="utf-8"))


def _pattern(term: str) -> re.Pattern[str]:
    words = r"\s+".join(re.escape(w) for w in term.split())
    return re.compile(rf"(?<![{_HEB}])[{_PREFIXES}]{{0,3}}{words}(?![{_HEB}])")


_TERMS: list[tuple[str, re.Pattern[str]]] = [(t, _pattern(t)) for t in _CONFIG["terms"]]
_ALWAYS: frozenset[str] = frozenset(_CONFIG.get("always_flag_types", []))


def normalize(text: str) -> str:
    text = _INVISIBLE.sub("", _HEB_PUNCT.sub(" ", text))
    return _PUNCT.sub(" ", _NIQQUD.sub("", text))


def check(text: str, incident_types: list[str]) -> list[str]:
    """Matched terms, plus 'type:<type>' for each given type that always flags. Empty list = no flag."""
    clean = normalize(text)
    found = [term for term, pat in _TERMS if pat.search(clean)]
    found += [f"type:{t}" for t in incident_types if t in _ALWAYS]
    return found


_TERM_TYPES: dict[str, str] = _CONFIG.get("term_types") or {}


def types_for(found: list[str]) -> list[str]:
    """Incident types for the red-flag terms found, used when a routine session has to become an incident."""
    types = {t.split(":", 1)[1] if t.startswith("type:") else _TERM_TYPES.get(t, "self_harm_concern") for t in found}
    return sorted(types)
