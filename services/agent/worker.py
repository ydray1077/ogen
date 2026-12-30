"""SQS consumer: one message per logged entry, one assessment per involved student.
A message is deleted only when every assessment in it was written (or ignored as no longer pending).
Otherwise it becomes visible again after the visibility timeout; after 3 receives SQS moves it to the DLQ,
and the records job marks the assessment failed after 10 minutes.

Run: uv run python worker.py
"""
import json
import logging
import time
from datetime import datetime, timezone

import risk_graph

log = logging.getLogger("agent.worker")


class Worker:
    def __init__(self, sqs, queue_url: str, make_llm, records, model_name: str = "", callbacks=None,
                 visibility: int = 180, names=None):
        self.sqs, self.url, self.make_llm, self.records = sqs, queue_url, make_llm, records
        self.model_name, self.callbacks, self.visibility = model_name, callbacks, visibility
        self.names = names
        self._llm = None

    def handle(self, payload: dict) -> None:
        if self._llm is None:
            self._llm = self.make_llm()
        graph = risk_graph.build(self._llm, self.records, model_name=self.model_name, callbacks=self.callbacks,
                                 names=self.names)
        for a in payload.get("assessments", []):
            risk_graph.run(graph, a["assessment_id"], a["student_id"], datetime.now(timezone.utc))

    def process_one(self, wait: int = 20) -> bool | None:
        """True: handled and deleted. False: failed, left for retry. None: no message."""
        resp = self.sqs.receive_message(QueueUrl=self.url, MaxNumberOfMessages=1, WaitTimeSeconds=wait,
                                        VisibilityTimeout=self.visibility)
        msgs = resp.get("Messages") or []
        if not msgs:
            return None
        msg = msgs[0]
        try:
            self.handle(json.loads(msg["Body"]))
        except Exception:
            log.exception("assessment failed; the message will be retried")
            return False
        self.sqs.delete_message(QueueUrl=self.url, ReceiptHandle=msg["ReceiptHandle"])
        return True

    def loop(self) -> None:
        while True:
            try:
                self.process_one()
            except Exception:  # SQS itself unreachable
                log.exception("receive failed")
                time.sleep(10)


if __name__ == "__main__":
    import boto3

    import tracing
    from clients import RecordsClient
    from config import settings
    from llm import make_llm
    from names import NameFinder

    logging.basicConfig(level=logging.INFO)
    s = settings()
    if not s.queue_url:
        raise SystemExit("QUEUE_URL is not set")
    Worker(boto3.client("sqs", region_name=s.aws_region), s.queue_url, lambda: make_llm(s.plan_model, s.aws_region),
           RecordsClient(s.records_url, s.records_token), model_name=s.plan_model,
           callbacks=tracing.callbacks(),
           names=NameFinder(s.names_url, s.names_model) if s.names_url else None).loop()
