"""Outbox → SQS. Rows are written in the same transaction as the entry; this sends them and marks them sent.
If SQS is down, rows stay unsent and the next run sends them."""
import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

import models

log = logging.getLogger("records.relay")


def run_once(session: Session, sqs, queue_url: str, batch: int = 50) -> int:
    rows = session.scalars(select(models.Outbox).where(models.Outbox.sent_at.is_(None))
                           .order_by(models.Outbox.id).limit(batch).with_for_update(skip_locked=True)).all()
    sent = 0
    for row in rows:
        try:
            sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps({"type": row.event_type, **row.payload}))
        except Exception:
            log.exception("SQS send failed; will retry")
            break
        row.sent_at = datetime.now(timezone.utc)
        sent += 1
    session.commit()
    return sent
