import boto3
import pytest
from moto import mock_aws

import main
import models
import notify
from conftest import COUNSELOR, PRINCIPAL, VICE, as_staff, staff_id
from helpers import count, incident_body, rows
from test_review import assessed, review
from test_sessions import session_body


class FakeNotifier:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def publish(self, kind):
        if self.fail:
            raise RuntimeError("SNS down")
        self.sent.append(kind)


@pytest.fixture
def notifier():
    n = FakeNotifier()
    main.app.state.notifier = n
    yield n
    main.app.state.notifier = None


def add_rule(client, who=PRINCIPAL, **rule):
    return client.post("/alert-rules", json=rule, headers=as_staff(who))


def log(client, types=("violence",), student=1):
    return client.post("/incidents", json=incident_body(student_ids=[student], types=list(types)),
                       headers=as_staff(COUNSELOR))


def rule_alerts(who=PRINCIPAL):
    return rows(models.Alert, models.Alert.kind == "rule", models.Alert.staff_id == staff_id(who))


def test_type_rule_fires_for_incident_not_session(client, notifier):
    assert add_rule(client, kind="type", params={"type": "threat"}).status_code == 201
    log(client, types=("violence",))
    assert rule_alerts() == []
    log(client, types=("violence", "threat"))
    assert len(rule_alerts()) == 1 and rule_alerts()[0].student_id == 1
    client.post("/incidents", json=session_body(student_ids=[1], description="דיברנו על איומים"),
                headers=as_staff(COUNSELOR))
    assert len(rule_alerts()) == 1
    assert "rule" in notifier.sent


def test_count_rule_fires_on_crossing_only(client, notifier):
    add_rule(client, kind="count", params={"type": "violence", "n": 2})
    log(client)
    assert rule_alerts() == []
    log(client)
    assert len(rule_alerts()) == 1
    log(client)
    assert len(rule_alerts()) == 1


def test_level_rule_fires_on_crossing(client, notifier):
    add_rule(client, kind="level", params={"min_level": 3})
    a1 = assessed(client, level=3)
    review(client, a1, final_level=3, final_escalate=False)
    assert len(rule_alerts()) == 1
    a2 = assessed(client, level=3)
    review(client, a2, final_level=3, final_escalate=False)
    assert len(rule_alerts()) == 1


def test_rules_are_personal(client):
    rid = add_rule(client, kind="type", params={"type": "threat"}).json()["id"]
    assert client.get("/alert-rules", headers=as_staff(VICE)).json() == []
    assert client.delete(f"/alert-rules/{rid}", headers=as_staff(VICE)).status_code == 404
    assert client.delete(f"/alert-rules/{rid}", headers=as_staff(PRINCIPAL)).status_code == 204


def test_rule_validation(client):
    assert add_rule(client, kind="type", params={"type": "weather"}).status_code == 422
    assert add_rule(client, kind="count", params={"type": "violence", "n": 0}).status_code == 422
    assert add_rule(client, kind="level", params={"min_level": 5}).status_code == 422


def test_red_flag_notifies(client, notifier):
    client.post("/incidents", json=incident_body(description="רוצה למות"), headers=as_staff(COUNSELOR))
    assert notifier.sent == ["red_flag"]


def test_notifier_failure_keeps_alert(client):
    main.app.state.notifier = FakeNotifier(fail=True)
    try:
        r = client.post("/incidents", json=incident_body(description="רוצה למות"), headers=as_staff(COUNSELOR))
        assert r.status_code == 201
        assert count(models.Alert, models.Alert.kind == "red_flag") == 3
    finally:
        main.app.state.notifier = None


@mock_aws
def test_sns_message_has_no_student_details():
    sns = boto3.client("sns", region_name="us-east-1")
    arn = sns.create_topic(Name="t")["TopicArn"]
    msg = notify.message("escalation")
    assert "עוגן" in msg["body"] and "תלמיד" not in msg["subject"]
    notify.SnsNotifier(sns, arn).publish("escalation")  # does not raise


def edit(client, inc_id, **kw):
    return client.put(f"/incidents/{inc_id}", json=incident_body(**kw), headers=as_staff(COUNSELOR))


def test_edit_typo_does_not_refire_type_rule(client, notifier):
    add_rule(client, kind="type", params={"type": "violence"})
    inc = log(client).json()
    assert len(rule_alerts()) == 1
    edit(client, inc["id"], student_ids=[1], types=["violence"], description="תיקון ניסוח")
    assert len(rule_alerts()) == 1


def test_edit_adding_type_or_student_fires_for_the_new_part_only(client, notifier):
    add_rule(client, kind="type", params={"type": "threat"})
    inc = log(client, types=("violence",)).json()
    edit(client, inc["id"], student_ids=[1], types=["violence", "threat"])
    assert [a.student_id for a in rule_alerts()] == [1]
    edit(client, inc["id"], student_ids=[1, 2], types=["violence", "threat"])
    assert sorted(a.student_id for a in rule_alerts()) == [1, 2]


def test_edit_does_not_refire_count_rule(client, notifier):
    add_rule(client, kind="count", params={"type": "violence", "n": 1})
    inc = log(client).json()
    assert len(rule_alerts()) == 1
    edit(client, inc["id"], student_ids=[1], types=["violence"], description="פרטים נוספים")
    assert len(rule_alerts()) == 1


def test_aws_clients_fail_fast():
    cfg = notify.aws_config()
    assert cfg.connect_timeout <= 2 and cfg.read_timeout <= 5 and cfg.retries["max_attempts"] <= 1
