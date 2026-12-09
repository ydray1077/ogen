# Ogen Step 3: Risk Assessment, Review, Alerts — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Every logged entry (incident or session) is assessed in the background. Each involved student gets a level on the 1–4 scale and a "why flagged" block, with escalation to management when needed. A professional confirms or changes the assessment. Alerts appear in the app and by email.

**Architecture:**
- **records:**
  - relays its outbox to SQS,
  - stores assessment results written by the agent's worker (which calls records as the `agent` service, with no staff id),
  - runs the review flow, alert rules and the stuck-assessment job,
  - publishes a short notice to SNS for every new alert.
- **agent:**
  - gains a worker process (`worker.py`) that long-polls SQS,
  - runs the risk graph per student: patterns in code → anonymize → one Bedrock rubric call → quote check → score → why → write back,
  - deletes the message only when every student has been written.

**Spec:** `docs/spec.md` §3 steps 2–5 and "Alerts", §6 "Risk assessment", FR3–FR5, FR7, NFR5–NFR8, and the outside-the-happy-path rows for Bedrock, records, schema, quotes and SNS.

## Global Constraints

- **Levels**, from `agent/skills/scale.yaml`: 1 לא בסכנה, 2 קיים סיכון פוטנציאלי, 3 בסיכון, 4 חייב התערבות. `escalate` = level 4, or `red_flag_signs` = 3.
- **Dimensions** are scored 0–3. Computed in code: `frequency`, `trend`. Read by the model: `severity`, `role`, `red_flag_signs`, `protective_factors`. Protective factors subtract.
- **Only incidents count** toward frequency and trend. Sessions feed only the model-read dimensions.
- **The model sees the anonymized file only.** It never sees names or classes.
- **A model quote must appear in the anonymized text** after whitespace is collapsed. Otherwise it is dropped. A model dimension left with no quote scores 0 and is marked `unsupported`.
- **The SNS email never contains student details.** It says only "new alert of kind X; open Ogen".
- **Idempotency:** a result written for an assessment whose status is not `pending` is ignored (200, `{"ignored": true}`). An SQS message is deleted only after all of its assessments are written.
- **Tests never call AWS.** SQS and SNS are injected clients (moto in tests). Bedrock is a fake LLM.
- **Errors** use the standard format. **Synthetic data only.**

## Review Focus

1. **A student who appears in two incidents logged in a row:** two pending assessments. Reviewing the newer one supersedes the older one, and the older one's late write is ignored. Test in T2.
2. **A file with only sessions:** frequency and trend stay 0, the model dimensions still apply, and nothing crashes on the empty incident list. Test in T5.
3. **A model reply with scores outside 0–3, a missing dimension, quotes not in the text, or invalid JSON:** scores are clamped, a missing dimension or one with no quotes scores 0 (`unsupported`), and invalid JSON gets one retry and then the message is not deleted. Tests in T5 and T6.
4. **Escalation turned off at review:** the open escalation alerts are marked `overridden` with the reviewer's name. **Turned on:** new alerts. Tests in T2.
5. **SNS or SQS down:** the in-app alert and the DB state stay correct, the outbox keeps the row unsent, and the next run sends it. Tests in T3 and T4.

---

### T1: records — service actor, assessment results, escalation alerts
- **Files:** `auth.py`, `config.py` (`SERVICE_PERMISSIONS`), `routes/assessments.py`, `assessments.py`, `models.py` (assessment columns `patterns`, `why`), `migrations.py`; tests in `tests/test_assessment_write.py`.
- **Service actor:** a service listed in `SERVICE_PERMISSIONS` (default `agent:student.view|assessment.write`) may call without `X-Staff-Id`. The actor then has `staff_id=None` and `service="agent"`, and `access_log.staff_id` is null.
- **The outbox payload** gains `assessments: [{assessment_id, student_id}]`.
- **`PUT /assessments/{id}/result`** (`assessment.write`), body `{patterns, dimensions, why, level 1–4, escalate, suggested_emotion {state, intensity}, inferred_role, skill_version, model}`.
  - It returns 200 with the assessment, or `{"ignored": true, "status": ...}` when the assessment is not pending.
  - It sets `participants.inferred_role`.
  - When `escalate` is true, it writes one `escalation` alert per active staff member with `alerts.receive`. The reason is "AI · ממתין לבדיקה: <why[0].text>", with `assessment_id` set.
- **Tests:** write → `pending_review`; write twice → the second is ignored; write to a superseded assessment → ignored; escalate → alerts go only to `alerts.receive` holders; the agent can read a file without a staff id, and the access_log row has service `agent` and a null staff id.

### T2: records — review, level, failure and retry
- **Files:** `routes/review.py`, `jobs.py`; tests in `tests/test_review.py`.
- **`GET /review/queue`** (`assessment.review`) returns `pending_review` and `failed` assessments, newest first, with the student's name and class, level, escalate, why, dimensions and the entry's kind.
- **`POST /assessments/{id}/review`** (`assessment.review`), body `{final_level, final_escalate, reason?}`, only while the assessment is `pending_review`.
  - **Result:** `confirmed` when both final values equal the proposed ones; otherwise `changed`, and `reason` is required (422 without it).
  - **Writes:** a `reviews` row, plus `students.level` and `level_since`.
  - **Older assessments:** the student's older `pending_review` assessments become `superseded`.
  - **Escalation turned off:** the open escalation alerts become `overridden`, with the note "בוטל ע״י <name>".
  - **Escalation turned on:** new escalation alerts are written.
  - **Level rules** then run (T3).
- **`jobs.fail_stuck(session, now) -> int`:** a `pending` assessment older than 10 minutes becomes `failed`. It runs every 60 s in the lifespan.
- **`POST /assessments/{id}/retry`** (`assessment.review`): `failed` → `pending`, with a new outbox event for that one assessment.
- **Tests:** one test per bullet above, plus Review Focus 1 and 4.

### T3: records — alert rules and SNS
- **Files:** `models.py` (`AlertRule`), `rules.py`, `notify.py`, `routes/alert_rules.py`; tests in `tests/test_rules.py`.
- **Rules API:** `GET`, `POST` and `DELETE /alert-rules` act on your own rules only (`alerts.receive`). The kinds are:
  - `count {type, n, days=30}`
  - `type {type}`
  - `level {min_level}`
- **Evaluation:**
  - **When an incident (not a session) is created:**
    - **`type` rule:** fires when the incident includes T.
    - **`count` rule:** fires when the student's incidents that include T in the last 30 days reach N, counting this one, and were below N before it.
  - **When a level is set at review:**
    - **`level` rule:** fires when the new level ≥ L and the old level was below L (or null).
  - **Each rule fires one `rule` alert per student**, to the rule's owner.
- **`notify.Notifier`** is a Protocol with `publish(kind: str) -> None`. `SnsNotifier(client, topic_arn)` is used when `SNS_TOPIC_ARN` is set; otherwise `NullNotifier`. It is called after the commit for each new alert kind, wrapped in try/except, and logs failures.
- **Tests:** `type` and `count` rules fire once, sessions never trigger them, a `level` rule fires on crossing only, someone else's rules are invisible, the SNS message has no student name (moto), and an SNS failure keeps the alert.

### T4: records — outbox relay to SQS
- **Files:** `relay.py` (`run_once(session, sqs, queue_url) -> int`, marking `sent_at`); a 5 s loop in the lifespan when `QUEUE_URL` is set; tests in `tests/test_relay.py` (moto).
- **Tests:** unsent rows are sent and marked; an SQS error keeps the rows unsent, and the next run sends them; a row that was already sent is not resent.

### T5: agent — patterns, scoring, why (pure)
- **Files:** `skills/scale.yaml` (weights, thresholds, labels), `skills/rubric.md`, `risk_math.py`; tests in `tests/test_risk_math.py`.
- **`patterns(file, now) -> dict`** returns `{incidents_30, incidents_prev_30, incidents_90, repeated_types: {type: n}, red_flags: n, sessions_30}`.
- **`code_scores(p)`:**
  - **frequency:** 0 / 1 / 2 / 3 for 0 / 1 / 2 / ≥3 incidents in 30 days.
  - **trend:** 3 if the rise against the previous 30 days is ≥ 2; 2 if it is 1; 1 if the count is level and > 0; otherwise 0.
- **`check_quotes(dims, text) -> dims`** drops quotes that are not in the text, scores a dimension with no quotes 0, and marks it `unsupported`.
- **`score(code, model, scale) -> (total, level, escalate)`:**
  - **Weights:** frequency 1, trend 1, severity 1.5, role 0.5, red_flag_signs 2, protective −1.
  - **Levels:** < 3 → 1, < 7 → 2, < 11 → 3, otherwise 4.
  - **`red_flag_signs`** has a floor of 2 when the file has any red-flag entry.
- **`why(code, model, patterns, weights) -> list[{dimension, text}]`** returns the top 3 positive contributions. A code dimension is explained by its numbers in Hebrew; a model dimension by its first quote.
- **Tests:** one per function, including clamping, the sessions-only file and every level boundary.

### T6: agent — risk graph and SQS worker
- **Files:** `risk_graph.py`, `worker.py`, `clients.py` (`RecordsClient.as_service()`, `put_result`); tests in `tests/test_risk_graph.py` and `tests/test_worker.py` (moto SQS, respx, fake LLM).
- **Graph nodes:** `load` (the file, as the service) → `patterns` → `anonymize` → `rate` (one LLM call, JSON per the rubric; invalid JSON gets one retry and then raises) → `check` → `score` → `why` → `write` (PUT result).
- **The worker:**
  - `handle(payload)` runs the graph for each `{assessment_id, student_id}`.
  - `loop(sqs, url)` long-polls with `WaitTimeSeconds=20` and `VisibilityTimeout=180`, and deletes a message only on full success.
- **Tests:**
  - the happy path writes a level and why;
  - the model never sees names;
  - an invalid JSON twice raises and the message is not deleted;
  - when records is down the message is not deleted;
  - a superseded result is ignored and the message is deleted;
  - a sessions-only file still gets an assessment.

### T7: frontend — review queue and assessments
- **Files:** `src/app/review/page.tsx`, `src/app/review/ReviewForm.tsx` and its actions; the student page shows the current level, its `level_since`, and the latest assessment's why; Nav gains "תור בדיקה" for `assessment.review`.
- **Review card:**
  - **What it shows:** the student, the proposed level (Hebrew label), escalate, the why list and the dimensions with quotes.
  - **The form:** confirm, or change the level and escalation with a reason (required when changing).
  - **Failed assessments** show "ההערכה נכשלה" and a "נסה שוב" button.

### T8: deploy
- **SQS:** queue `yonathann-ogen-assessments`, plus `-dlq`, `maxReceiveCount` 3.
- **SNS:** topic `yonathann-ogen-alerts`, with an email subscription to an address the user gives. The user confirms it by email.
- **IAM:** the role gains `sqs:SendMessage`, `sqs:ReceiveMessage`, `sqs:DeleteMessage` and `sqs:GetQueueAttributes` on the queue, and `sns:Publish` on the topic.
- **Settings:** `QUEUE_URL` and `SNS_TOPIC_ARN` in `records.env` and `agent.env`.
- **Worker:** a systemd unit `ogen-agent-worker`.
- **Check on the server:** log an incident with a red flag → an assessment within 2 minutes → review in the queue → level on the file → the email arrives.
