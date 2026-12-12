import type { Metadata } from "next";
import Link from "next/link";
import Nav from "@/components/Nav";
import RiskBadge from "@/components/RiskBadge";
import { currentUser } from "@/lib/auth";
import { attempt, openAlerts, reviewQueue, type Loaded } from "@/lib/data";
import { ALERT_KIND, alertReason, alertStudentLinks } from "@/lib/alerts";
import { attentionStudents, homePrimary, showsReviewNote, sortAlerts, sortQueue, waitingOnly } from "@/lib/home";
import { countText, fmtDate, fmtDay, levelLabel, noReviewRightsText, whyLine } from "@/lib/labels";
import { failedText } from "@/lib/review";
import { canSeeAlerts } from "@/lib/nav";
import { call, type Alert, type QueueItem, type Student } from "@/lib/records";

export const metadata: Metadata = { title: { absolute: "בית · עוגן" } };

const LOAD_ERROR = "לא הצלחנו לטעון את הנתונים. נסו לרענן את הדף.";
const ATTENTION_ROWS = 8;
const PREVIEW_ROWS = 3;

function LoadError() {
  return <p className="banner bad" role="alert">{LOAD_ERROR}</p>;
}

function Empty({ text }: { text: string }) {
  return (
    <div className="empty">
      <span className="empty-icon" aria-hidden="true">✓</span>
      <p className="empty-title">{text}</p>
    </div>
  );
}

function AttentionCard({ students }: { students: Loaded<Student[]> }) {
  const list = students.ok ? attentionStudents(students.data) : [];
  return (
    <section className="card" id="attention" aria-labelledby="attention-title">
      <div className="card-header">
        <h2 id="attention-title">תלמידים שדורשים תשומת לב</h2>
        <p className="card-sub">ברמת &quot;חייב התערבות&quot; או &quot;בסיכון&quot;. הסדר: &quot;חייב התערבות&quot; קודם, ובכל רמה מהסימון החדש ביותר.</p>
        <p className="card-sub">הסיבה לסימון מופיעה בראש התיק של כל תלמיד.</p>
      </div>
      {!students.ok ? <LoadError /> : list.length === 0 ? <Empty text={"אין כרגע תלמידים ברמת \"בסיכון\" ומעלה."} /> : (
        <ul className="row-list">
          {list.slice(0, ATTENTION_ROWS).map((s) => (
            <li key={s.id} className="row attention-row">
              <Link href={`/students/${s.id}`} className="row-title">{s.name}</Link>
              <span className="row-meta row-class">{s.class_name}</span>
              <RiskBadge level={s.level} />
              {s.level_since && <span className="row-meta row-since">מאז {fmtDay(s.level_since)}</span>}
            </li>
          ))}
        </ul>
      )}
      {students.ok && (
        <p><Link href="/students" className="forward">לכל התלמידים ({students.data.length})</Link></p>
      )}
    </section>
  );
}

function ReviewCard({ queue }: { queue: Loaded<QueueItem[]> }) {
  // Failed assessments are not waiting for a decision: counted apart, and not in the preview.
  const items = queue.ok ? sortQueue(waitingOnly(queue.data)) : [];
  const failed = queue.ok ? queue.data.length - items.length : 0;
  return (
    <section className="card" id="review" aria-labelledby="review-title">
      <div className="card-header">
        <h2 id="review-title">הערכות שממתינות לבדיקה{queue.ok && ` (${items.length})`}</h2>
      </div>
      {!queue.ok ? <LoadError /> : (
        <>
          {items.length === 0 ? <Empty text="אין הערכות שממתינות לבדיקה." /> : (
            <ul className="row-list">
              {items.slice(0, PREVIEW_ROWS).map((a) => (
                <li key={a.id} className="row stacked">
                  <p className="row-line">
                    <Link href={`/students/${a.student_id}`} className="row-title">{a.student_name}</Link>
                    <span className="row-meta">{a.class_name}</span>
                    <span>הצעת המערכת: {levelLabel(a.level)}</span>
                    {a.escalate && <span className="badge warn">המלצה להסלמה</span>}
                  </p>
                  {a.why && a.why.length > 0 && (
                    <p className="row-meta">{whyLine(a.why[0])}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
          {failed > 0 && <p className="card-sub">{failedText(failed)}. אפשר להפעיל {failed === 1 ? "אותה" : "אותן"} מחדש בתחתית תור הבדיקה.</p>}
          {(items.length > 0 || failed > 0) && <p><Link href="/review" className="button">לתור הבדיקה</Link></p>}
        </>
      )}
    </section>
  );
}

function AlertBadge({ kind }: { kind: string }) {
  const cls = kind === "red_flag" ? "badge flag" : kind === "escalation" ? "badge warn" : "badge";
  return <span className={cls}>{ALERT_KIND[kind] ?? kind}</span>;
}

function AlertsCard({ alerts, canRules }: { alerts: Loaded<Alert[]>; canRules: boolean }) {
  const items = alerts.ok ? sortAlerts(alerts.data) : [];
  return (
    <section className="card" id="alerts" aria-labelledby="alerts-title">
      <div className="card-header">
        <h2 id="alerts-title">התראות פתוחות{alerts.ok && ` (${items.length})`}</h2>
      </div>
      {!alerts.ok ? <LoadError /> : items.length === 0 ? <Empty text="אין התראות פתוחות." /> : (
        <ul className="row-list">
          {items.slice(0, PREVIEW_ROWS).map((a) => {
            const links = alertStudentLinks(a);
            return (
              <li key={a.id} className="row stacked">
                <p className="row-line"><AlertBadge kind={a.kind} /><span className="row-meta">{fmtDate(a.created_at)}</span></p>
                <p>{alertReason(a.reason)}</p>
                {links.length > 0
                  ? <p className="link-row">{links.map((l) => <Link key={l.href} href={l.href} className="forward">{l.label}</Link>)}</p>
                  : a.kind === "red_flag" && <p className="row-meta">הדגל נשלח על התיעוד עצמו. התיעוד מסומן &quot;דגל אדום&quot; ביומן של כל תלמיד שמופיע בו.</p>}
              </li>
            );
          })}
        </ul>
      )}
      <p className="link-row">
        <Link href="/alerts" className="forward">לכל ההתראות</Link>
        {canRules && <Link href="/settings/alerts" className="forward">כללי ההתראה שלי</Link>}
      </p>
    </section>
  );
}

function ManageCard() {
  return (
    <section className="card" aria-labelledby="manage-title">
      <h2 id="manage-title">ניהול</h2>
      <ul className="link-list">
        <li><Link href="/admin/roles" className="forward">תפקידים והרשאות</Link></li>
      </ul>
    </section>
  );
}

/** For staff who receive red flags but cannot review assessments: why they have no review queue. */
function ReviewNote({ role }: { role: string }) {
  return (
    <section className="banner info" aria-labelledby="review-note-title">
      <h2 id="review-note-title" className="banner-title">הערכות שממתינות לבדיקה</h2>
      <p>{noReviewRightsText(role)}</p>
    </section>
  );
}

export default async function Home() {
  const me = await currentUser();
  const has = (p: string) => me.permissions.includes(p);
  const seeAlerts = canSeeAlerts(me.permissions);
  // Lists only: a student's file is never loaded here, because every file load is written to the access log.
  const [students, queue, alerts] = await Promise.all([
    has("student.view") ? attempt(() => call<Student[]>("/students", { staffId: me.staff_id })) : null,
    has("assessment.review") ? attempt(() => reviewQueue(me.staff_id)) : null,
    seeAlerts ? attempt(() => openAlerts(me.staff_id)) : null,
  ]);
  const waiting = queue?.ok ? waitingOnly(queue.data).length : null;
  const primary = homePrimary(me.permissions, waiting);

  const attention = students?.ok ? attentionStudents(students.data) : null;
  const urgentStudents = attention?.some((s) => s.level === 4) ?? false;
  const flags = alerts?.ok ? alerts.data.filter((a) => a.kind === "red_flag").length : 0;

  return (
    <>
      <Nav me={me} />
      <main>
        <header className="page-header">
          <div className="page-header-text">
            <h1>שלום, {me.name}</h1>
            <p className="page-sub">{me.role}</p>
          </div>
          {primary && <Link href={primary.href} className="button">{primary.label}</Link>}
        </header>

        {(attention || queue?.ok || alerts?.ok) && (
          <div className="stat-grid">
            {attention && (
              <Link href="/students?attention=1" className={urgentStudents ? "card stat is-urgent" : "card stat"}>
                <span className="stat-label">דורשים תשומת לב</span>
                <span className="stat-value">{attention.length}</span>
                <span className="stat-sub">ברמת &quot;בסיכון&quot; ומעלה</span>
              </Link>
            )}
            {queue?.ok && (
              <Link href="/review" className="card stat">
                <span className="stat-label">ממתינות לבדיקה</span>
                <span className="stat-value">{waiting}</span>
                <span className="stat-sub">הערכות סיכון</span>
              </Link>
            )}
            {alerts?.ok && (
              <Link href="/alerts" className={flags > 0 ? "card stat is-urgent" : "card stat"}>
                <span className="stat-label">התראות פתוחות</span>
                <span className="stat-value">{alerts.data.length}</span>
                {flags > 0 && <span className="stat-sub">מהן {countText(flags, "דגל אדום אחד", "דגלים אדומים")}</span>}
              </Link>
            )}
          </div>
        )}

        {has("roles.manage") && <ManageCard />}

        <div className="grid-2">
          <div className="stack">
            {students && <AttentionCard students={students} />}
          </div>
          <div className="stack">
            {queue && <ReviewCard queue={queue} />}
            {showsReviewNote(me.permissions) && <ReviewNote role={me.role} />}
            {alerts && <AlertsCard alerts={alerts} canRules={has("alerts.receive")} />}
            {has("student.view") && (
              <section className="card" aria-labelledby="regs-title">
                <h2 id="regs-title">על מה נשענות תוכניות הפעולה</h2>
                <p>על חוזרי מנכ״ל, ובנוסף על תקנון בית הספר אם הועלה.</p>
                {has("school.manage") && <p className="card-sub">באותו דף אפשר גם להעלות, להחליף או להסיר את התקנון.</p>}
                <p><Link href="/school" className="forward">לתקנון בית הספר</Link></p>
              </section>
            )}
          </div>
        </div>
      </main>
    </>
  );
}
