"""Email notice for new alerts through SNS. The message never carries student details: it only says that
an alert of some kind is waiting in Ogen. Failures are logged; the in-app alert is already committed."""
import logging
from typing import Protocol

from fastapi import Request
from sqlalchemy.orm import Session

from config import settings

log = logging.getLogger("records.notify")
LABELS = {"red_flag": "דגל אדום", "escalation": "הסלמה לבדיקה", "rule": "כלל התראה אישי"}


class Notifier(Protocol):
    def publish(self, kind: str) -> None: ...


class NullNotifier:
    def publish(self, kind):
        pass


def message(kind: str) -> dict:
    return {"subject": "עוגן: התראה חדשה",
            "body": f"נוספה התראה מסוג \"{LABELS.get(kind, kind)}\" במערכת עוגן. היכנסו למערכת כדי לראות את הפרטים."}


class SnsNotifier:
    def __init__(self, client, topic_arn: str):
        self.client, self.topic_arn = client, topic_arn

    def publish(self, kind):
        m = message(kind)
        self.client.publish(TopicArn=self.topic_arn, Subject=m["subject"], Message=m["body"])


def aws_config():
    """SNS and SQS calls happen next to a user's request or in a background loop: fail fast, never hang."""
    from botocore.config import Config

    return Config(connect_timeout=2, read_timeout=5, retries={"max_attempts": 1, "mode": "standard"})


def from_request(request: Request) -> Notifier:
    n = getattr(request.app.state, "notifier", None)
    if n is None:
        s = settings()
        if s.sns_topic_arn:
            import boto3

            n = SnsNotifier(boto3.client("sns", region_name=s.aws_region, config=aws_config()), s.sns_topic_arn)
        else:
            n = NullNotifier()
        request.app.state.notifier = n
    return n


def after_commit(session: Session, notifier: Notifier) -> None:
    for kind in sorted(session.info.pop("alert_kinds", set())):
        try:
            notifier.publish(kind)
        except Exception:
            log.exception("could not send the %s notice", kind)
