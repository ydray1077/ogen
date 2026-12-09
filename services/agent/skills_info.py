"""The skill files the agent runs with, and their version (content hash, so it works without git)."""
import hashlib
from functools import lru_cache
from pathlib import Path

SKILLS = Path(__file__).with_name("skills")


@lru_cache
def read(name: str) -> str:
    return (SKILLS / name).read_text(encoding="utf-8")


@lru_cache
def version() -> str:
    h = hashlib.sha256()
    for p in sorted(SKILLS.glob("*")):
        h.update(p.name.encode() + b"\0" + p.read_bytes())
    return h.hexdigest()[:12]
