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
| Red-flag rule (no AI): self-harm or abuse words alert at once | Importing a list of students; editing or removing a student |
| Personal alert rules; editable roles and permissions | More than one regulations file per school |
| **Alerts area** owned by the principal, who chooses by name who else sees it | |
| **Steps taken:** a log per entry and student of how staff handled it; the plan agent reads it | |
| **School regulations** (optional upload): plan steps that complement the circulars, never override them; conflicts shown | |
| A **tone dial** on the recommendation: general, authoritative, responsible, therapeutic | |

**Build order** (each step deployed before the next; cut from the end): 1) records, incident logging, profile, red-flag rule, CI/CD → 2) knowledge (RAG) + action plan → 3) async risk assessment, review, alerts (SQS, SNS) → 4) editors for alert rules and roles (seed data until then). All four are done. Added after them, each on its own branch and merged only after a check on the server: counseling sessions, participant roles, plan agent v2 (concerns, three tones, psychology sources, steps taken), school regulations, the tone dial, the redesign, the alerts area, and plans from a file of sessions only.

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
3. **Escalate.** `escalate` sends an `escalation` alert at once to every member of the alerts area (see Alerts), shown as "AI, awaiting review". The alert keeps the level it was raised at; a level 4 escalation shows red and sorts with the red flags.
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

**Action plan** ("Build plan" on a student, `plan.create`): the agent reads the file with its steps taken, splits it into concerns, chooses from the circulars' table of contents the sections that apply to this event, reads them whole, writes the duties, puts them in the order to do them, then writes the recommendation and the school-regulation steps, checks the citations in code, and saves a new plan version. A file of routine sessions only also gets a plan: the agent reads the sessions as a whole and names each concern's type. An empty file gets `409 NOTHING_TO_PLAN`.

The plan screen leads with the recommendation, hidden behind **"קבל המלצה"**. It opens a dial: כללית at 12, סמכותית at 3, אחראית at 6, טיפולית at 9. Each position shows a text the plan already stored, so the dial makes no model call; a tone with no draft is greyed out. Below it, the circular steps are one numbered list in the order to do them, "must" and "must not" mixed, under "מיד", "עוד היום", "בימים הקרובים" and "בשבועות הבאים", each with its source (plans from before this have no times and show one list); then the school steps and, if any, the conflict box.

**Personal background** (`student.background`): one shared text per student, "רקע אישי", up to 5,000 characters, near the top of the file. Whoever opens the file reads it. A version number refuses a save over someone else's newer text and shows it. Saving starts no assessment and no alert; the next assessment and the next plan read it before the entries, with names replaced. In the assessment it may support `red_flag_signs` and `protective_factors`; code drops quotes from it under `severity` and `role`. In the plan it shapes the summary and the recommendation, and duties still answer logged entries. With no background, the prompts are byte-identical to a file without the feature.

**Steps taken** (`steps.record`): on the student file, each entry has a "צעדים שננקטו" log for that student: text, date taken, author. The author or anyone with `incident.edit` edits a step; there is no delete and no edit history. Steps do not change risk levels. The plan agent reads them: a past concern whose entries all have steps is "handled", so it gets no new immediate "must" lines, but it stays in the history and the reasoning.

**School regulations** (`school.manage`, on "פרופיל בית הספר"): one optional file, PDF, MD, DOCX or image, up to 10 MB; a new upload replaces it, delete returns to circulars only. knowledge extracts the text (scanned pages and images are read by Claude), splits it by the school's own chapters and stores it as a third collection. The mode is chosen at upload: up to 12,000 characters the whole text goes to the agent (`full`); longer, it is searched per concern (`search`). Circulars always prevail. With no regulations, the prompts are byte-identical to a plan without the feature.

**Alerts.** The alerts area belongs to whoever holds `alerts.manage` (the principal). She adds and removes other staff by name ("מי רואה את ההתראות"); a member added late gets a copy of the area's open alerts. Members get escalations and their personal rules' alerts. Red flags go to the members and to everyone with `alerts.red_flag`; a counselor outside the area sees them as red cards at the top of her review queue and closes them there. While no active staff member holds `alerts.manage`, holders of `assessment.review` are members, so escalations are never silenced. Each member manages their own rules: "≥ N incidents that include type T in 30 days", "any incident that includes type T", "level changed to ≥ L". Alerts appear in the app and by email (SNS), and each links to the files of its students. Only `assessment.review` closes a red flag, with a note.

## 4. Service architecture

```mermaid
flowchart LR
  FE[frontend · Next.js<br/>server-side calls only] --> R[records]
  FE --> A[agent]
  R -- IncidentLogged --> Q[(SQS + DLQ)]
  Q --> A
  A -- tools --> R
  A -- tools --> K[knowledge]
  R -- school regulations --> K
  R --> SNS[(SNS → email)]
  A --> B[Bedrock: Claude]
  K --> E[Bedrock: embeddings, Haiku]
  A --> LF[Langfuse]
```

| Service | Responsibility | Owns |
|---|---|---|
| **records** | Staff, roles, permissions, login, students, incidents, steps taken, assessments, reviews, saved plans, alert rules, alerts and the alerts area, access log, red-flag rule; passes regulation uploads to knowledge | `records` DB; publishes to SQS and SNS |
| **knowledge** | Loads circulars and professional sources, splits by section, tags, embeds, searches (RAG); extracts, splits and stores the school regulations | `knowledge` DB (pgvector): collections `circulars`, `psychology`, `regulations` |
| **agent** | LangGraph: risk assessment (SQS), action plan (HTTP), role suggestions (HTTP); records and knowledge are its tools | Skill files in `agent/skills/` (rubric, scale, plan steps), versioned in git, plus the installed `hebrew-content-writer` skill |
| **frontend** | Logging, student file and steps taken, review queue, alerts area, plan with the tone dial, school profile, settings | Nothing |

FastAPI + `uv` backends, Next.js frontend, HTTP between services, a DB per service, the course project's conventions (error format, decisions log, domain rules in skill files). OpenAPI in `contracts/openapi/<service>.json`.

## 5. Requirements

| # | Functional |
|---|---|
| FR1 | Log an entry. **Incident:** date, time, ≥ 1 student, ≥ 1 type picked together (violence, harassment, threat, verbal abuse, self-harm concern, other), description. **Session:** date, time, ≥ 1 student, summary, no types |
| FR2 | Entries show on every involved student's profile, newest first, marked "incident" or "session". Sessions are context for the agent (red flags, protective factors, mood); they never count toward incident patterns or incident-type alert rules |
| FR3 | Red-flag alert at once to the alerts area's members and to everyone with `alerts.red_flag` |
| FR4 | Agent assesses each involved student: role, dimensions with quotes, level, escalate, and a "why flagged" block: the 2–3 biggest reasons, each with its numbers or quote |
| FR5 | Reviewers confirm or change assessments; changes need a reason; the agent's version is kept |
| FR6 | Action plan: must / must not, ranked together in the order to do them, and recommended. Each line carries the verbatim paragraph, circular number and title, section and in-force date, with its basis sentences marked; "recommended" is one block of at most 4 lines, with its sources, behind "קבל המלצה" with a tone dial |
| FR7 | Personal alert rules for members of the alerts area; alerts in the app and by email, each linking to its students' files |
| FR8 | Admin creates roles, gives them permissions from a fixed list, assigns staff |
| FR9 | Every view of a student's file is written to the access log |
| FR9b | Staff with `students.manage` add a student (full name, class) from the students page; the same name in the same class is refused. Gender is not asked and stays "not specified" |
| FR9c | Staff with `student.background` write and update one personal background per student; the next assessment and plan read it first |
| FR10 | Staff log the steps taken per entry and student; the plan agent treats a concern whose entries all have steps as handled |
| FR11 | The school uploads optional regulations; plans add steps "לפי תקנון בית הספר" and show each conflict with a circular, quoting both |
| FR12 | The owner of the alerts area (`alerts.manage`) adds and removes its members by name |

| # | Non-functional |
|---|---|
| NFR1 | Synthetic data only: seed and a generator script, a fixed "demo system, all data is synthetic" bar on every screen, and a line on the login page asking not to enter real details. The browser talks only to the frontend server; services listen on localhost |
| NFR1b | The model never sees names or classes: the agent sends the file with students replaced by "תלמיד א'", "תלמיד ב'" |
| NFR2 | Every endpoint checks a permission: `incident.create`, `session.create`, `incident.edit` (both kinds), `student.view` (file, plans), `students.manage` (add students), `student.background` (write the personal background), `assessment.review` (queue, retry, close red flag), `steps.record`, `plan.create`, `alerts.manage` (owns the alerts area), `alerts.red_flag`, `roles.manage`, `school.manage` (regulations). Area membership is checked by one function used by every route. Services use per-service tokens; on plans the agent forwards the staff id and the access log records both |
| NFR3 | Errors are JSON `{error: {code, message, details}}` |
| NFR4 | Timeouts: 5 s between services, 60 s for Bedrock; 1 retry |
| NFR5 | Assessment idempotent per (incident, incident version, student); writes to superseded assessments are ignored; 3 failures → DLQ |
| NFR6 | Assessments and plans store the skill-folder hash and the model id; every agent LLM call is traced in Langfuse. knowledge's calls (tagging and embeddings at load time, regulation extraction) are not traced yet |
| NFR7 | Saving an incident < 1 s; assessment ready within 2 min |

**Outside the happy path**

| Case | Behavior |
|---|---|
| Bedrock or records down during assessment | Message retried with backoff; 3 failures → DLQ; marked `failed` after 10 min; reviewers can retry. The red-flag rule is unaffected |
| Model output fails the schema | One retry with the error, then failed |
| A quote is not in the file | Quote dropped; a dimension left without quotes scores 0, marked "unsupported" |
| Red flag fired, agent says low | Both stay visible to the reviewer |
| knowledge down during a plan | `503 KNOWLEDGE_UNAVAILABLE`; no plan without sources |
| A plan line cites a passage outside the chosen sections, or the ordering step finds it is meant for another situation | Line dropped; the plan shows how many were |
| No circular section applies to the event | No duties; the plan says so and still gives a recommendation |
| The ordering step fails | The duties stay as written, without times |
| No section for an incident type | Plan says "No circular found for: T" |
| Two circulars overlap or conflict | The line from the older circular (by in-force date) is dropped |
| A regulation conflicts with a circular | The step follows the circular; the conflict box quotes both. A school line citing a section listed in a conflict is dropped |
| Regulations file is legacy `.doc`, over 10 MB, or yields no text | Rejected with a message; the old file, if any, stays |
| The Hebrew language edit fails or breaks a guard (aliases, length) | The original text is kept; the plan is never blocked |
| The file has sessions only | Plan from the sessions as a whole; an empty file gets `409 NOTHING_TO_PLAN` |
| No one holds `alerts.manage` | Holders of `assessment.review` are area members; the alerts page says no one owns the area |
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
3. **Anonymize:** names and classes are replaced by "תלמיד א'", "תלמיד ב'". A small open Hebrew model (GolemPII-v2-small) inside the worker first reads the free text for names the records do not hold (nicknames, parents, therapists), which become "אדם 1", "אדם 2". The text does not leave the machine for this, and if the step fails nothing goes to Bedrock. Words of danger ("סכין") are never replaced.
4. One Bedrock call rates only what needs reading the text, 0–3 each with quotes: severity, role in incidents, red-flag signs, protective factors.
5. Code checks the quotes, computes a weighted sum (protective factors subtract) and maps it to a level by the thresholds in `scale.yaml`. Red-flag signs rated 3 (a plan, an attempt, or warning signs that add up across the file, to the student or to others) set level 4 and escalate, whatever the sum: a file of routine sessions has no incidents to add to the sum, yet can hold the clearest pattern. Any red-flag entry keeps red-flag signs at 2 or more. `escalate` = level 4. *(The escalation rules are our call; they live in the file.)*
6. **"Why flagged", in code:** the 2–3 dimensions that added most to the score, each with its numbers ("3 violence incidents in 30 days, 0 in the 30 before") or its quote. Shown to reviewers next to the level.
7. Write back (tool).

Weights, thresholds and the rubric text are tuned by us in `agent/skills/`.

**Action plan (LangGraph).**

```mermaid
flowchart LR
  load --> anonymize --> analyze --> retrieve
  anonymize --> select --> retrieve --> duties --> order
  order --> recommend --> edit_recs --> verify
  order --> edit_duties --> verify
  order --> school --> verify
  verify --> save
```

1. **Load** the file with its steps taken; **anonymize** it (step texts too, since they name staff).
2. **Analyze:** the model splits the event and the file history into up to 4 concerns, each with a type, a search question and `handled` (every entry behind it has steps). A file of sessions only: the model reads them as a whole and picks each concern's type.
3. **Select**, alongside analyze: the model reads the event, the background and the table of contents of all the circulars (circular, chapter and section titles, ~300 lines), says who was involved and how serious it was, and names up to 6 sections that apply. A chapter for other students (special education, kindergarten, separated parents) is chosen only if the file or background says so; no form field marks it. Code checks the ids and adds the chapter's "כללי" section. Search by similarity did this before, and failed: four passages per concern, cut from their chapter, put special-education and divorced-parents steps in a plan about a push.
   **Retrieve:** those sections whole, each under its circular, chapter and title (up to 120,000 characters), plus, per concern, the psychology collection (professional sources, each with its licence) and the school regulations (all sections in `full` mode, found per concern in `search` mode).
4. **Duties:** "must" (immediate steps: who, what, when) and "must not", from the one part of those sections that fits the event's severity. No new immediate "must" for a handled concern that is not part of the latest entry. Each line names its basis sentences, and names overlapping circulars so code keeps the newer one.
   **Order:** the model ranks the duties (safety first, then what the circular wants the same day, then what depends on an earlier step, then support and follow-up), gives each a time (`now`, `today`, `days`, `later`), and drops one whose passage is meant for another situation. Code keeps any step the model forgot and makes the list follow the times.
5. Then three branches in parallel, all waiting for the ordered duties:
   - **Recommend:** a short draft per tone (authoritative, responsible, therapeutic), then, as a therapist, one general recommendation of at most 4 lines in the tone or tones the case needs, with its sources. The dial shows these stored texts.
   - **School:** only when regulations exist. Given the agreed duties, it adds lines "לפי תקנון בית הספר" and reports conflicts with circulars. It runs after the duties so the regulations never crowd them out (a real test showed exactly that when they shared one step).
   - **Language edit** of the duties and of the recommendation, with the installed `hebrew-content-writer` skill, on anonymized text and with guards.
Lines name chunk ids; they never copy text. The shared context is a Bedrock prompt-cache prefix.
6. **Verify**, in code: each line's chunk belongs to a chosen section; school lines and conflicts cite only sections given to the model. Code then attaches the **verbatim paragraph**, circular number and title, section, in-force date and the highlighted basis sentences, so the quote shown to management can never be invented by the model.
7. **Save** a new plan version, names restored.

**Role suggestions.** While staff type an incident, Haiku suggests each student's role from the anonymized description; it fills only roles not yet chosen.

**Red-flag rule** (records, no AI): word list in `records/red_flags.yaml`, matched with optional Hebrew prefixes (ו ה ש ב ל כ מ). Negation is ignored, so when in doubt it fires. We draft the first list; a professional must check it.

**Circulars.** Plain text with clear headings, split at circular / chapter / section boundaries, keeping circular number and title, section number and title, in-force date (from the header), and the paragraph text as is. One Claude Haiku call per chunk at load time adds incident-type tags (editable). A chunk with no tag is `general`.

**Models** (Bedrock, us-east-1): Claude Haiku 5.5 for assessment, plans, reading regulation images, role suggestions and circular tags (the course account blocks Sonnet and above); Cohere Embed Multilingual v3 for Hebrew search.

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
  STAFF ||--o| ALERT_MEMBER : "is in the area"
  PARTICIPANT ||--o{ TREATMENT_STEP : has
  CIRCULAR ||--|{ CHUNK : has
  REGULATIONS ||--|{ CHUNK : has
```

| Entity | Main fields |
|---|---|
| role, role_permission, staff | role: id, name · role_permission: role_id, permission · staff: id, name, email, password_hash, role_id, active |
| student | id, name, class, level (1–4), level_since |
| student_background | student_id, text, version, updated_by, updated_at |
| incident | id, kind (`incident`, `session`), version, occurred_at, types (one or more for incidents, none for sessions), description, created_by, red_flag |
| participant | incident_id, incident_version, student_id, role (staff-chosen; null on sessions and older rows), inferred_role (legacy model guess, read only for older rows) |
| assessment | id, incident_id, incident_version, student_id, patterns (json), dimensions (json + quotes), why (json), level, escalate, skill_version, model, status (`pending`, `pending_review`, `confirmed`, `changed`, `superseded`, `failed`) |
| review | assessment_id, reviewer_id, final_level, final_escalate, reason |
| treatment_step | id, incident_id, student_id, text, taken_on, created_by, created_at, updated_by, updated_at |
| plan | id, student_id, version, lines (json: kind `must`/`must_not`/`school`, text, chunk_id, circular_number, circular_title, section, quote, in-force date, highlights, `when`), recommendation (json: general text, drafts per tone, sources), removed_lines, not_found_types, school_conflicts (json), skill_version, model |
| alert_rule | id, staff_id, kind (`count`, `type`, `level`), params |
| alert | id, staff_id, student_id, incident_id, incident_version, kind (`red_flag`, `escalation`, `rule`), assessment_id, level (escalations), reason, status (`open`, `overridden`, `closed`), note, created_at, read_at |
| alert_member | staff_id, added_by, created_at |
| access_log | staff_id, on_behalf_of, student_id, action, at |
| circular, chunk, regulations *(knowledge)* | circular: number, title, collection (`circulars`, `psychology`), publisher, license, in-force date · chunk: id, circular_number, collection (adds `regulations`), section, title, text, tags, embedding · regulations (one row): filename, uploaded_at, chars, mode (`full`, `search`), text |

## 8. Cloud architecture

```mermaid
flowchart TB
  GH[GitHub Actions<br/>CI on PR · CD on merge] -- SSH --> EC2
  subgraph AWS us-east-1
    EC2[EC2 t3.medium · Elastic IP · nginx<br/>frontend, records, knowledge, agent, agent worker, PostgreSQL 16 + pgvector<br/>· Docker Compose]
    SQS[(SQS + DLQ)]
    SNS[(SNS → email)]
    BR[Bedrock]
  end
  EC2 --> SQS & SNS & BR
  EC2 --> LF[Langfuse Cloud]
  GH -- images --> GHCR[(ghcr.io)] --> EC2
```

Only port 80 (nginx → frontend) and 22 are open. IAM instance profile, no keys on the box; the role may invoke three Bedrock models and use one queue and one topic. **Postgres runs on the EC2, not RDS:** RDS needs subnets in two availability zones, and the course account's default VPC has one; this was the planned fallback. Logs stay with the containers on the box (no CloudWatch yet). No HTTPS yet; acceptable only because all data is synthetic. Details and resource ids: [deploy.md](deploy.md).

## 9. Test plan

| Level | What | Tools |
|---|---|---|
| Unit | Red-flag matcher, alert rules, alerts-area membership, pattern counts, score → level, "why flagged", quote and citation checks, circular and regulations splitters, regulation text extraction per format and mode choice | pytest |
| Unit: frontend | Plan helpers (step order, tone dial options), form helpers | node --test |
| Regulations off | With no regulations, the plan prompts are byte-identical to a plan without the feature | pytest |
| Fairness | The same file under different names and classes gets the same level and reasons | pytest (recorded model answers) |
| API | Every endpoint, every permission, every row of "outside the happy path" | pytest + TestClient |
| Between services | Agent tools against mocked records and knowledge | respx |
| AWS | SQS, SNS | moto |
| AI | Bedrock mocked with recorded answers; each graph node | pytest |
| AI quality: risk | The generator's pattern students (worsening, quiet with one red flag, one-off) with an expected level, on the real model on demand; results in Langfuse | script |
| AI quality: citations | Golden set of ~10 synthetic cases with the right circular sections, fixed by us: the right section is among those read, the plan cites at least one right section and none unrelated. On demand on the real model (results in Langfuse); in CI with recorded answers | pytest + script |
| UI | Log → assess → review → alert → plan; the demo files (quiet pattern and four more whole-file patterns) on the server | Manual demo script |

CI runs everything but AI quality on every PR; CD deploys to EC2 on merge to `main`.
