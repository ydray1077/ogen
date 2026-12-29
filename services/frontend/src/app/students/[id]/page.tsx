import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Nav from "@/components/Nav";
import RiskBadge from "@/components/RiskBadge";
import { currentUser } from "@/lib/auth";
import { ASSESSMENT_STATUS, fmtDate, fmtDay, GENDERS, INCIDENT_TYPES, levelLabel, noReviewRightsText, whyParts } from "@/lib/labels";
import { call, RecordsError, type AssessmentSummary, type FileIncident, type Plan, type StudentFile } from "@/lib/records";
import { roleLabel } from "@/lib/roles";
import BackgroundCard from "./Background";
import PlanSection from "./PlanSection";
import RolesEditor from "./RolesEditor";
import StepsCell from "./StepsCell";

export const metadata: Metadata = { title: "תיק תלמיד" };

const REVIEWED = ["confirmed", "changed"];

/** One assessment: its status line, the reasons (the main content) and the reviewer's reason for a change. */
function AssessmentDetails({ a }: { a: AssessmentSummary }) {
  return (
    <>
      <p className="status-line">
        <strong>{ASSESSMENT_STATUS[a.status] ?? a.status}</strong>
        {a.level !== null && <span>הצעת המערכת: {levelLabel(a.level)}</span>}
        {a.final_level !== null && <span>רמה סופית: <strong>{levelLabel(a.final_level)}</strong></span>}
        {a.escalate && <span className="badge warn">הוסלם להנהלה</span>}
        <span className="row-meta">הערכה מ־{fmtDate(a.created_at)}</span>
      </p>
      {a.why && a.why.length > 0 && (
        <ul className="why-list">
          {a.why.map((w, i) => {
            const p = whyParts(w);
            return <li key={i}><strong>{p.label}:</strong> {p.quoted ? `״${p.text}״` : p.text}</li>;
          })}
        </ul>
      )}
      {a.review_reason && <p className="muted">סיבת השינוי בבדיקה: {a.review_reason}</p>}
    </>
  );
}

/** The newest assessment while it is not final (running, awaiting review, failed): what happens next. */
function NextSteps({ a, canReview, role }: { a: AssessmentSummary; canReview: boolean; role: string }) {
  if (a.status === "pending_review") {
    return (
      <div className="banner info">
        <p>עד הבדיקה, רמת הסיכון בראש התיק נשארת כפי שנקבעה בבדיקה הקודמת.</p>
        {canReview ? <p><Link href="/review" className="forward">לבדיקת ההערכה</Link></p> : <p>{noReviewRightsText(role)}</p>}
      </div>
    );
  }
  if (a.status === "pending") {
    return <p className="banner info" role="status">המערכת מעריכה את התיעוד האחרון. רעננו את הדף בעוד דקה או שתיים.</p>;
  }
  if (a.status === "failed") {
    return (
      <div className="banner warn">
        <p>המערכת לא הצליחה להשלים את ההערכה. אפשר להפעיל אותה מחדש בדף &quot;הערכות ואירועים&quot; (הרשאת &quot;בדיקת הערכות&quot;).</p>
        {canReview && <p><Link href="/review" className="forward">לדף &quot;הערכות ואירועים&quot;</Link></p>}
      </div>
    );
  }
  return null;
}

/** "למה סומן". When the newest assessment is still open (awaiting review, running or failed), the level in the
 *  header is the one set at the last review: first its reasons, then, apart, the new assessment. */
function WhySection({ assessments, level, canReview, role }: {
  assessments: AssessmentSummary[]; level: number | null; canReview: boolean; role: string;
}) {
  const newest = assessments[0];
  const open = newest && ["pending_review", "pending", "failed"].includes(newest.status);
  const current = open ? assessments.find((a) => REVIEWED.includes(a.status)) : undefined;
  return (
    <section className="card anchor-target" id="why" aria-labelledby="why-title">
      <div className="card-header">
        <h2 id="why-title">למה סומן</h2>
        <p className="card-sub">{open ? "מה הוביל לרמת הסיכון הנוכחית, ומה בהערכה החדשה." : "מה הוביל להערכת הסיכון האחרונה."}</p>
      </div>
      {!newest ? (
        <p className="muted">אין עדיין הערכת סיכון לתלמיד. המערכת מעריכה אוטומטית אחרי כל תיעוד של אירוע או שיחה.</p>
      ) : !open ? (
        <AssessmentDetails a={newest} />
      ) : (
        <>
          <div className="why-current">
            <h3>הרמה הנוכחית: {levelLabel(level)}</h3>
            {current ? <AssessmentDetails a={current} />
              : <p className="muted">אין בתיק הערכה קודמת שאושרה בבדיקה, ולכן אין פירוט לרמה הנוכחית.</p>}
          </div>
          <div className="why-new">
            <h3>{newest.status === "pending_review" ? "הערכה חדשה ממתינה לבדיקה"
              : newest.status === "pending" ? "הערכה חדשה בתהליך" : "הערכה חדשה לא הושלמה"}</h3>
            <AssessmentDetails a={newest} />
            <NextSteps a={newest} canReview={canReview} role={role} />
          </div>
        </>
      )}
    </section>
  );
}

const kindLabel = (i: FileIncident) => (i.kind === "session" ? "שיחה" : i.from_session ? "שיחה שהפכה לאירוע" : "אירוע חריג");

export default async function StudentPage({ params }: { params: Promise<{ id: string }> }) {
  const me = await currentUser();
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let file: StudentFile;
  try {
    file = await call<StudentFile>(`/students/${id}/file`, { staffId: me.staff_id });
  } catch (e) {
    if (e instanceof RecordsError && e.status === 404) notFound();
    throw e;
  }
  const { student } = file;
  let plan: Plan | null = null;
  try {
    plan = await call<Plan>(`/students/${id}/plans/latest`, { staffId: me.staff_id });
  } catch (e) {
    if (!(e instanceof RecordsError && e.status === 404)) throw e;
  }
  const has = (p: string) => me.permissions.includes(p);
  const canRecord = has("incident.create") || has("session.create");
  const canEditRoles = has("incident.create") || has("incident.edit");
  // Newest first (a stable sort keeps the server's order for records at the same time).
  const incidents = [...file.incidents].sort((a, b) => new Date(b.occurred_at).getTime() - new Date(a.occurred_at).getTime());
  const recordHref = `/incidents/new?student=${student.id}`;

  return (
    <>
      <Nav me={me} />
      <main>
        <nav aria-label="נתיב" className="breadcrumbs">
          <ol>
            <li><Link href="/students">תלמידים</Link></li>
            <li aria-current="page">{student.name}</li>
          </ol>
        </nav>

        <header className="page-header">
          <div className="page-header-text">
            <h1>{student.name}</h1>
            <ul className="chips header-chips" aria-label="פרטי התלמיד">
              <li><span className="badge">כיתה {student.class_name}</span></li>
              <li><span className="badge">{GENDERS[student.gender] ?? student.gender}</span></li>
              <li><RiskBadge level={student.level} large /></li>
              {/* level_since: when a review last set the level (services/records/routes/review.py), also when it kept it */}
              {student.level_since && <li><span className="badge">נקבעה בבדיקה ב־{fmtDay(student.level_since)}</span></li>}
            </ul>
          </div>
          {canRecord && <Link href={recordHref} className="button secondary">תיעוד עבור {student.name}</Link>}
        </header>

        <nav className="anchor-nav" aria-label="קטעים בתיק">
          <a href="#background">רקע אישי</a>
          <a href="#why">למה סומן</a>
          <a href="#plan">תוכנית פעולה</a>
          <a href="#log">יומן ({incidents.length})</a>
        </nav>

        <BackgroundCard studentId={student.id} background={file.background ?? null} canEdit={has("student.background")} />

        <WhySection assessments={file.assessments} level={student.level} canReview={has("assessment.review")} role={me.role} />

        <PlanSection studentId={student.id} plan={plan} canBuild={has("plan.create")} />

        <section className="card anchor-target" id="log" aria-labelledby="log-title">
          <div className="card-header">
            <h2 id="log-title">יומן אירועים ושיחות ({incidents.length})</h2>
          </div>
          {incidents.length === 0 ? (
            <div className="empty">
              <p className="empty-title">אין עדיין תיעוד בתיק.</p>
              {canRecord && <Link href={recordHref} className="button secondary">תיעוד עבור {student.name}</Link>}
            </div>
          ) : (
            <ol className="timeline">
              {incidents.map((i) => {
                const isIncident = i.kind !== "session";
                const participants = i.participants ?? [];
                return (
                  <li key={`${i.id}-${i.version}`}
                    className={["tl-item", isIncident && "incident", i.red_flag && "red-flag"].filter(Boolean).join(" ")}>
                    <div className="tl-head">
                      <span className={isIncident ? "chip incident" : "chip"}>{kindLabel(i)}</span>
                      <time className="tl-date" dateTime={i.occurred_at}>{fmtDate(i.occurred_at)}</time>
                      {i.red_flag && <span className="badge flag">דגל אדום</span>}
                    </div>
                    {i.from_session && <p className="field-help">בשיחה הופיע ביטוי מסוכן, ולכן היא נשמרה כאירוע חריג.</p>}
                    {isIncident && i.types.length > 0 && (
                      <p className="tl-meta"><span className="muted">סוג האירוע:</span> {i.types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</p>
                    )}
                    {isIncident && (
                      <p className="tl-meta">התפקיד של {student.name} באירוע: <strong>{roleLabel(i.my_role)}</strong></p>
                    )}
                    <p className="tl-body">{i.description}</p>
                    {isIncident && participants.length > 0 && (
                      <p className="tl-meta">
                        <span className="muted">מעורבים:</span>{" "}
                        {participants.map((p) => `${p.name} (${roleLabel(p.role)})`).join(", ")}
                      </p>
                    )}
                    {isIncident && participants.length > 0 && canEditRoles && (
                      <RolesEditor studentId={student.id} incidentId={i.id} participants={participants} />
                    )}
                    <div className="tl-steps">
                      <h3>צעדים שננקטו</h3>
                      <StepsCell studentId={student.id} incidentId={i.id} steps={i.steps ?? []} myId={me.staff_id}
                        canAdd={has("steps.record")} canEditAll={has("incident.edit")} />
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </section>
      </main>
    </>
  );
}
