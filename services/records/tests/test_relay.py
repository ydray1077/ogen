import json

import boto3
from moto import mock_aws

import db
import models
import relay
from conftest import COUNSELOR, as_staff
from helpers import incident_body, rows


@mock_aws
def test_relay_sends_unsent_and_marks(client):
    sqs = boto3.client("sqs", region_name="us-east-1")
    url = sqs.create_queue(QueueName="q")["QueueUrl"]
    client.post("/incidents", json=incident_body(student_ids=[1, 2]), headers=as_staff(COUNSELOR))
    with db.SessionLocal() as s:
        assert relay.run_once(s, sqs, url) == 1
        assert relay.run_once(s, sqs, url) == 0
    msgs = sqs.receive_message(QueueUrl=url, MaxNumberOfMessages=10)["Messages"]
    assert len(msgs) == 1
    body = json.loads(msgs[0]["Body"])
    assert body["type"] == "IncidentLogged" and len(body["assessments"]) == 2
    assert all(o.sent_at for o in rows(models.Outbox))


class BrokenSqs:
    def send_message(self, **kw):
        raise RuntimeError("SQS down")


def test_relay_keeps_rows_when_sqs_down(client):
    client.post("/incidents", json=incident_body(), headers=as_staff(COUNSELOR))
    with db.SessionLocal() as s:
        assert relay.run_once(s, BrokenSqs(), "url") == 0
    assert all(o.sent_at is None for o in rows(models.Outbox))
