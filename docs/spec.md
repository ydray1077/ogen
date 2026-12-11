# Ogen — Spec

Case management for a school's management team: log unusual incidents, get an action plan grounded in the director-general circulars (חוזרי מנכ"ל), and flag students who need intervention.

## 1. Business

- **Users:** the school's management team (principal, vice principal, counselor, coordinator). The team and its roles differ between schools, so neither is hard-coded.
- **Today:** counselors must document every incident (violence, harassment, threats) and do it in a paper diary. Choosing a response means searching ~435 pages of circulars by hand; the Ministry's chatbot returns quotes, often wrong ones.
- **Pain:** no history per student, no view across incidents, no early warning when a quiet student's file turns worrying.
- **Status:** a new product, approved as the project topic by the course staff, to be sold to schools later. All data here is fictitious.

## 2. The solution

| In scope | Out of scope |
|---|---|
| Log an entry, either an **unusual incident** (date, time, students from a list, a role for each student, one or more types, description) or a **regular counseling session** (date, time, student(s), summary). It lands on every involved student's profile | Access for parents or students |
| **Risk agent:** after each incident, rates each involved student on our scale and decides whether to raise the file to management | Several schools per deployment |
| A professional reviews every assessment | Real identity provider (simple login for now) |
| **Action plan:** must / must not / recommended; each line shows the exact paragraph and which circular and section it comes from | Chat with the circulars |
| One recommendation, at most 4 lines, in the tone(s) the case needs | Free-form chat with the agent |
| Red-flag rule (no AI): self-harm or abuse words alert at once | Importing students (seed data) |
| Personal alert rules; editable roles and permissions | |

**Build order** (each step deployed before the next; cut from the end): 1) records, incident logging, profile, red-flag rule, CI/CD → 2) knowledge (RAG) + action plan → 3) async risk assessment, review, alerts (SQS, SNS) → 4) editors for alert rules and roles (seed data until then).

**Approaches.** Chosen: three services, assessment in the background from SQS, and a written rubric the model fills. Rejected:
- **One `ai` service:** the circulars change rarely and the skill files constantly.
- **Assessment while saving:** a 10–20 s wait, and a Bedrock outage loses it.
- **Five services:** no gain at this size.
- **A free "expert psychologist" prompt:** inconsistent and untestable.

## 3. User flows

**Logging an incident (main flow)**

```mermaid
sequenceDiagram
  actor C as Counselor
  participant FE as frontend
  participant R as records
  participant Q as SQS
  participant A as agent
  C->>FE: date, time, students, types, description
  FE->>R: POST /incidents
  R->>R: save, pending assessment per student, red-flag check, outbox
  R-->>FE: 201
  R->>Q: IncidentLogged
  Q->>A: IncidentLogged
  A->>R: GET /students/{id}/file (tool)
  A->>A: rubric → level, escalate (Bedrock)
  A->>R: POST /assessments
  R->>R: escalation alert, alert rules → in-app + SNS email
```

1. **Save.** The entry (incident or session) lands on each involved student's profile, with one `pending` assessment per student: **every entry triggers an assessment**, so something said in passing in a routine session is read too. A red-flag word (in either kind), or "self-harm concern" among an incident's types, creates a `red_flag` alert at once. On an incident every student needs a role the staff chose (initiator, target, witness, involved); while they type, the agent suggests roles (`POST /roles/suggest`, Haiku, names replaced) and fills only the ones not yet chosen. Both agents read the roles, never guess them. A routine session with a red-flag word is re-filed as an incident (each student starts as "involved") (type from the word: self-harm, harm at home, sexual), so it gets incident handling: circulars, rules, plan.
2. **Assess.** Per student, the agent:
   - infers their part (initiator, target, witness, involved),
   - rates the rubric dimensions with quotes,
   - computes the level and `escalate`.
3. **Escalate.** `escalate` sends an `escalation` alert at once to everyone with `alerts.receive`, shown as "AI, awaiting review".
4. **Review** (`assessment.review`): confirm, or change the level or escalation with a reason.
   - The reviewed level becomes the student's level and fires "level changed" rules.
   - It supersedes that student's older `pending_review` assessments. Each assessment judges the whole file, so the newest wins.
   - Escalation turned off: the alert is kept, marked "overridden by <reviewer>". Turned on: an alert goes out now.
5. **Failure.** A `pending` assessment older than 10 min is marked `failed` by a records job. "Retry" publishes it again. The DLQ is for inspection only.

**Editing an incident** (`incident.edit`, or whoever logged it):
- creates a new version and re-runs the red-flag check,
- supersedes open assessments of the old version and creates `pending` ones,
- leaves fired alerts in place, marked "incident edited",
- keeps the student's level until the new assessment is reviewed.

**Action plan** ("Build plan" on a student, `plan.create`): the agent reads the file, splits it into concerns, searches knowledge per concern, writes the plan, checks the citations in code, and saves a new plan version.

**Alerts.** Escalation and red-flag alerts always go out. Each staff member with `alerts.receive` also manages their own rules: "≥ N incidents that include type T in 30 days", "any incident that includes type T", "level changed to ≥ L". Alerts appear in the app and by email (SNS). Only `assessment.review` closes a red flag, with a note.

## 4. Service architecture

```mermaid
flowchart LR
  FE[frontend · Next.js<br/>server-side calls only] --> R[records]
  FE --> A[agent]
  R -- IncidentLogged --> Q[(SQS + DLQ)]
  Q --> A
  A -- tools --> R
  A -- tools --> K[knowledge]
  R --> SNS[(SNS → email)]
  A --> B[Bedrock: Claude]
  K --> E[Bedrock: embeddings]
  A & K --> LF[Langfuse]
```

| Service | Responsibility | Owns |
|---|---|---|
| **records** | Staff, roles, permissions, login, students, incidents, assessments, reviews, saved plans, alert rules, alerts, access log, red-flag rule | `records` DB; publishes to SQS and SNS |
| **knowledge** | Loads circulars, splits by section, tags, embeds, searches (RAG) | `knowledge` DB (pgvector) |
| **agent** | LangGraph: risk assessment (SQS) and action plan (HTTP); records and knowledge are its tools | Skill files in `agent/skills/` (rubric, scale, plan steps), versioned in git |
| **frontend** | Logging, student file, review queue, alerts, plan, settings | Nothing |

FastAPI + `uv` backends, Next.js frontend, HTTP between services, a DB per service, the course project's conventions (error format, decisions log, domain rules in skill files). OpenAPI in `contracts/openapi/<service>.json`.

## 5. Requirements

| # | Functional |
|---|---|
| FR1 | Log an entry. **Incident:** date, time, ≥ 1 student, ≥ 1 type picked together (violence, harassment, threat, verbal abuse, self-harm concern, other), description. **Session:** date, time, ≥ 1 student, summary, no types |
| FR2 | Entries show on every involved student's profile, newest first, marked "incident" or "session". Sessions are context for the agent (red flags, protective factors, mood); they never count toward incident patterns or incident-type alert rules |
| FR3 | Red-flag alert at once to everyone with `alerts.red_flag` |
| FR4 | Agent assesses each involved student: role, dimensions with quotes, level, escalate, and a "why flagged" block: the 2–3 biggest reasons, each with its numbers or quote |
| FR5 | Reviewers confirm or change assessments; changes need a reason; the agent's version is kept |
| FR6 | Action plan: must / must not / recommended. Each line carries the verbatim paragraph, circular number and title, and section; "recommended" is one block of at most 4 lines, with its sources |
| FR7 | Personal alert rules; alerts in the app and by email |
| FR8 | Admin creates roles, gives them permissions from a fixed list, assigns staff |
| FR9 | Every view of a student's file is written to the access log |

| # | Non-functional |
|---|---|
| NFR1 | Synthetic data only: seed and a generator script, a fixed "demo system, all data is synthetic" bar on every screen, and a line on the login page asking not to enter real details. The browser talks only to the frontend server; services listen on localhost |
| NFR1b | The model never sees names or classes: the agent sends the file with students replaced by "תלמיד א'", "תלמיד ב'" |
| NFR2 | Every endpoint checks a permission: `incident.create`, `session.create`, `incident.edit` (both kinds), `student.view` (file, plans), `assessment.review` (queue, retry, close red flag), `plan.create`, `alerts.receive`, `alerts.red_flag`, `roles.manage`. Services use per-service tokens; on plans the agent forwards the staff id and the access log records both |
| NFR3 | Errors are JSON `{error: {code, message, details}}` |
| NFR4 | Timeouts: 5 s between services, 60 s for Bedrock; 1 retry |
| NFR5 | Assessment idempotent per (incident, incident version, student); writes to superseded assessments are ignored; 3 failures → DLQ |
| NFR6 | Assessments and plans store the skill-folder git hash and the model id; every LLM call traced in Langfuse |
| NFR7 | Saving an incident < 1 s; assessment ready within 2 min |

**Outside the happy path**

| Case | Behavior |
|---|---|
| Bedrock or records down during assessment | Message retried with backoff; 3 failures → DLQ; marked `failed` after 10 min; reviewers can retry. The red-flag rule is unaffected |
| Model output fails the schema | One retry with the error, then failed |
| A quote is not in the file | Quote dropped; a dimension left without quotes scores 0, marked "unsupported" |
| Red flag fired, agent says low | Both stay visible to the reviewer |
| knowledge down during a plan | `503 KNOWLEDGE_UNAVAILABLE`; no plan without sources |
| A plan line cites a section that wasn't retrieved, or whose tags match none of the file's incident types (nor `general`) | Line dropped; the plan shows "N lines removed: no matching source" |
| No section for an incident type | Plan says "No circular found for: T" |
| Missing permission | `403 FORBIDDEN` |
| SNS email fails | The in-app alert still exists |

## 6. AI design

**Risk scale** (`agent/skills/scale.yaml`):

| Level | Name |
|---|---|
| 1 | לא בסכנה (not at risk) |
| 2 | קיים סיכון פוטנציאלי (potential risk) |
| 3 | בסיכון (at risk) |
| 4 | חייב התערבות (must intervene) |

**Risk assessment (LangGraph).** Flags rest on clear patterns, and every flag explains itself.
1. Load the file (tool): incidents and reviewed assessments only.
2. **Patterns, in code (no AI):** incidents in the last 30 and 90 days, change against the previous 30 days, which incident types repeat, whether red flags occurred. These score the frequency and escalation-trend dimensions.
3. **Anonymize:** names and classes are replaced by "תלמיד א'", "תלמיד ב'".
4. One Bedrock call rates only what needs reading the text, 0–3 each with quotes: severity, role in incidents, red-flag signs, protective factors.
5. Code checks the quotes, computes a weighted sum (protective factors subtract) and maps it to a level by the thresholds in `scale.yaml`. `escalate` = level 4, or red-flag signs rated 3. *(The escalation level is our call; it lives in the file.)*
6. **"Why flagged", in code:** the 2–3 dimensions that added most to the score, each with its numbers ("3 violence incidents in 30 days, 0 in the 30 before") or its quote. Shown to reviewers next to the level.
7. Write back (tool).

Weights, thresholds and the rubric text are tuned by us in `agent/skills/`.

**Action plan.**
1. Load the file; anonymize it.
2. **Analyze:** the model splits the event and the file history into up to 4 concerns, each with a type and a search question.
3. **Retrieve** per concern: circular sections of that type only, plus the psychology collection (professional sources, each with its licence).
4. **Duties:** "must" (immediate steps: who, what, when) and "must not", from those sections.
5. **Recommend:** a short draft per tone (authoritative, responsible, therapeutic), then, as a therapist, one recommendation of at most 4 lines in the tone or tones the case needs, with its sources.
Lines name chunk ids; they never copy text. The shared context is a Bedrock prompt-cache prefix.
6. Code checks each line: the chunk was retrieved, and its tags match the file's types or `general`. Code then attaches the **verbatim paragraph**, circular number and title, and section from knowledge, so the quote shown to management can never be invented by the model.

**Red-flag rule** (records, no AI): word list in `records/red_flags.yaml`, matched with optional Hebrew prefixes (ו ה ש ב ל כ מ). Negation is ignored, so when in doubt it fires. We draft the first list; a professional must check it.

**Circulars.** Plain text with clear headings, split at circular / chapter / section boundaries, keeping circular number and title, section number and title, and the paragraph text as is. One Claude Haiku call per chunk at load time adds incident-type tags (editable). A chunk with no tag is `general`.

**Models.** Claude on Bedrock (us-east-1) for assessment and plans; a Bedrock multilingual embedding model for Hebrew search.

## 7. Data model

```mermaid
erDiagram
  ROLE ||--o{ ROLE_PERMISSION : has
  ROLE ||--o{ STAFF : has
  STUDENT ||--o{ PARTICIPANT : in
  INCIDENT ||--|{ PARTICIPANT : has
  PARTICIPANT ||--o{ ASSESSMENT : gets
  ASSESSMENT ||--o| REVIEW : has
  STUDENT ||--o{ PLAN : has
  STAFF ||--o{ ALERT_RULE : owns
  STAFF ||--o{ ALERT : receives
  CIRCULAR ||--|{ CHUNK : has
```

| Entity | Main fields |
|---|---|
| role, role_permission, staff | role: id, name · role_permission: role_id, permission · staff: id, name, email, password_hash, role_id, active |
| student | id, name, class, level (1–4), level_since |
| incident | id, kind (`incident`, `session`), version, occurred_at, types (one or more for incidents, none for sessions), description, created_by, red_flag |
| participant | incident_id, incident_version, student_id, role (staff-chosen; null on sessions and older rows), inferred_role (legacy model guess, read only for older rows) |
| assessment | id, incident_id, incident_version, student_id, patterns (json), dimensions (json + quotes), why (json), level, escalate, skill_version, model, status (`pending`, `pending_review`, `confirmed`, `changed`, `superseded`, `failed`) |
| review | assessment_id, reviewer_id, final_level, final_escalate, reason |
| plan | id, student_id, version, lines (json: kind, text, chunk_id, circular_number, circular_title, section, quote), removed_lines, skill_version |
| alert_rule | id, staff_id, kind (`count`, `type`, `level`), params |
| alert | id, staff_id, student_id, kind (`red_flag`, `escalation`, `rule`), assessment_id, reason, status (`open`, `overridden`, `closed`), note, created_at, read_at |
| access_log | staff_id, on_behalf_of, student_id, action, at |
| circular, chunk *(knowledge)* | circular: id, number, title · chunk: id, circular_id, section, title, text, tags, embedding |

## 8. Cloud architecture

```mermaid
flowchart TB
  GH[GitHub Actions<br/>CI on PR · CD on merge] -- SSH --> EC2
  subgraph AWS us-east-1
    EC2[EC2 · Elastic IP<br/>frontend, records, knowledge, agent · uv + systemd]
    RDS[(RDS PostgreSQL + pgvector)]
    SQS[(SQS + DLQ)]
    SNS[(SNS → email)]
    BR[Bedrock]
    CW[CloudWatch Logs]
  end
  EC2 --> RDS & SQS & SNS & BR & CW
  EC2 --> LF[Langfuse Cloud]
```

Only the frontend port is public. IAM instance profile, no keys on the box. If RDS isn't allowed in the course account: Postgres + pgvector on the EC2.

## 9. Test plan

| Level | What | Tools |
|---|---|---|
| Unit | Red-flag matcher, alert rules, pattern counts, score → level, "why flagged", quote and citation checks, circular splitter | pytest |
| Fairness | The same file under different names and classes gets the same level and reasons | pytest (recorded model answers) |
| API | Every endpoint, every permission, every row of "outside the happy path" | pytest + TestClient |
| Between services | Agent tools against mocked records and knowledge | respx |
| AWS | SQS, SNS | moto |
| AI | Bedrock mocked with recorded answers; each graph node | pytest |
| AI quality: risk | The generator's pattern students (worsening, quiet with one red flag, one-off) with an expected level, on the real model on demand; results in Langfuse | script |
| AI quality: citations | Golden set of ~10 synthetic cases with the right circular sections, fixed by us: the right section is in the top 8, the plan cites at least one right section and none unrelated. On demand on the real model (results in Langfuse); in CI with recorded answers | pytest + script |
| UI | Log → assess → review → alert → plan | Manual demo script |

CI runs everything but AI quality on every PR; CD deploys to EC2 on merge to `main`.
