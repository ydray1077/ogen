"""The skill files the agent runs with, and their version (content hash, so it works without git)."""
import hashlib
from functools import lru_cache
from pathlib import Path

SKILLS = Path(__file__).with_name("skills")
# Installed with `npx skills-il add skills-il/localization@v1.3.0-hebrew-content-writer` (see skills-lock.json);
# kept as installed so it can be updated the same way.
HEBREW = Path(__file__).with_name(".claude") / "skills" / "hebrew-content-writer"
HEBREW_FILES = ("SKILL.md", "references/hebrew-grammar-quick-ref.md")


@lru_cache
def read(name: str) -> str:
    return (SKILLS / name).read_text(encoding="utf-8")


@lru_cache
def hebrew_writer() -> str:
    """The hebrew-content-writer skill as the model reads it: SKILL.md without its front matter, then the
    grammar reference it points to."""
    skill = (HEBREW / HEBREW_FILES[0]).read_text(encoding="utf-8")
    if skill.startswith("---"):
        skill = skill.split("---", 2)[2]
    return skill.strip() + "\n\n" + (HEBREW / HEBREW_FILES[1]).read_text(encoding="utf-8").strip()


@lru_cache
def version() -> str:
    h = hashlib.sha256()
    for p in sorted(SKILLS.glob("*")):
        h.update(p.name.encode() + b"\0" + p.read_bytes())
    for name in HEBREW_FILES:
        h.update(name.encode() + b"\0" + (HEBREW / name).read_bytes())
    return h.hexdigest()[:12]
