"""Personal alert rules (T3). on_level runs inside the review transaction."""
from sqlalchemy.orm import Session


def on_level(session: Session, student_id: int, old: int | None, new: int) -> int:
    return 0
