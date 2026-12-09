"""Background jobs run by the records lifespan."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

import models

STUCK_AFTER = timedelta(minutes=10)
log = logging.getLogger("records.jobs")


def fail_stuck(session: Session, now: datetime) -> int:
    A = models.Assessment
    res = session.execute(update(A).where(A.status == "pending", A.created_at < now - STUCK_AFTER)
                          .values(status="failed"))
    session.commit()
    return res.rowcount


async def every(seconds: float, fn) -> None:
    while True:
        try:
            await asyncio.to_thread(fn)
        except Exception:  # keep the loop alive; the next run retries
            log.exception("background job failed")
        await asyncio.sleep(seconds)
