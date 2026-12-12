import type { Metadata } from "next";
import Link from "next/link";
import Nav from "@/components/Nav";
import RiskBadge from "@/components/RiskBadge";
import { currentUser } from "@/lib/auth";
import { attempt, openAlerts, reviewQueue, type Loaded } from "@/lib/data";
import { attentionStudents, homePrimary, sortAlerts, sortQueue } from "@/lib/home";
import { ALERT_KIND, alertReason, countText, DIMENSIONS, fmtDate, fmtDay, levelLabel } from "@/lib/labels";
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
        <p className="card-sub">ברמת &quot;חייב התערבות&quot; או &quot;בסיכון&quot;. החדשים ברמה קודם.</p>
      </div>
      {!students.ok ? <LoadError /> : list.length === 0 ? <Empty text={"אין כרגע תלמידים ברמת \"בסיכון\" ומעלה."} /> : (
        <ul className="row-list">
          {list.slice(0, ATTENTION_ROWS).map((s) => (
            <li key={s.id} className="row">
              <Link href={`/students/${s.id}`} className="row-title">{s.name}</Link>
              <span className="row-meta">{s.class_name}</span>
              <RiskBadge level={s.level} />
              {s.level_since && <span className="row-meta">מאז {fmtDay(s.level_since)}</span>}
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
  const items = queue.ok ? sortQueue(queue.data) : [];
  return (
    <section className="card" id="review" aria-labelledby="review-title">
      <div className="card-header">
        <h2 id="review-title">הערכות שממתינות לבדיקה{queue.ok && ` (${items.length})`}</h2>
      </div>
      {!queue.ok ? <LoadError /> : items.length === 0 ? <Empty text="אין הערכות שממתינות לבדיקה." /> : (
        <>
          <ul className="row-list">
            {items.slice(0, PREVIEW_ROWS).map((a) => (
              <li key={a.id} className="row stacked">
                <p className="row-line">
                  <Link href={`/students/${a.student_id}`} className="row-title">{a.student_name}</Link>
                  <span className="row-meta">{a.class_name}</span>
                  {a.status === "failed"
                    ? <span className="badge warn">ההערכה לא הושלמה</span>
                    : <span>הצעת המערכת: {levelLabel(a.level)}</span>}
                </p>
                {a.status !== "failed" && a.why && a.why.length > 0 && (
                  <p className="row-meta">{DIMENSIONS[a.why[0].dimension] ?? a.why[0].dimension}: {a.why[0].text}</p>
                )}
              </li>
            ))}
          </ul>
          <p><Link href="/review" className="button">לתור הבדיקה</Link></p>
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
          {items.slice(0, PREVIEW_ROWS).map((a) => (
            <li key={a.id} className="row stacked">
              <p className="row-line"><AlertBadge kind={a.kind} /><span className="row-meta">{fmtDate(a.created_at)}</span></p>
              <p>{alertReason(a.reason)}</p>
              {a.student_id && <p><Link href={`/students/${a.student_id}`} className="forward">לתיק התלמיד</Link></p>}
            </li>
          ))}
        </ul>
      )}
      <p className="link-row">
        <Link href="/alerts" className="forward">לכל ההתראות</Link>
        {canRules && <Link href="/settings/alerts" className="forward">כללי ההתראה שלי</Link>}
      </p>
    </section>
  );
}

function ManageCard({ roles, school }: { roles: boolean; school: boolean }) {
  return (
    <section className="card" aria-labelledby="manage-title">
      <h2 id="manage-title">ניהול</h2>
      <ul className="link-list">
        {roles && <li><Link href="/admin/roles" className="forward">תפקידים והרשאות</Link></li>}
        {school && <li><Link href="/school" className="forward">העלאת תקנון בית הספר</Link></li>}
      </ul>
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
  const primary = homePrimary(me.permissions, queue?.ok ? queue.data.length : null);
  const manage = has("roles.manage") || has("school.manage");
  const manageCard = manage && <ManageCard roles={has("roles.manage")} school={has("school.manage")} />;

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
              <a href="#attention" className={urgentStudents ? "card stat is-urgent" : "card stat"}>
                <span className="stat-label">דורשים תשומת לב</span>
                <span className="stat-value">{attention.length}</span>
                <span className="stat-sub">ברמת &quot;בסיכון&quot; ומעלה</span>
              </a>
            )}
            {queue?.ok && (
              <a href="#review" className="card stat">
                <span className="stat-label">ממתינות לבדיקה</span>
                <span className="stat-value">{queue.data.length}</span>
                <span className="stat-sub">הערכות סיכון</span>
              </a>
            )}
            {alerts?.ok && (
              <a href="#alerts" className={flags > 0 ? "card stat is-urgent" : "card stat"}>
                <span className="stat-label">התראות פתוחות</span>
                <span className="stat-value">{alerts.data.length}</span>
                {flags > 0 && <span className="stat-sub">מהן {countText(flags, "דגל אדום אחד", "דגלים אדומים")}</span>}
              </a>
            )}
          </div>
        )}

        {has("roles.manage") && manageCard}

        <div className="grid-2">
          <div className="stack">
            {students && <AttentionCard students={students} />}
          </div>
          <div className="stack">
            {queue ? <ReviewCard queue={queue} /> : !has("roles.manage") && (
              <p className="quiet-note">
                את הערכות הסיכון בודקים אנשי צוות עם הרשאת &quot;בדיקת הערכות&quot;. מנהל המערכת מגדיר הרשאות בדף &quot;תפקידים והרשאות&quot;.
              </p>
            )}
            {alerts && <AlertsCard alerts={alerts} canRules={has("alerts.receive")} />}
            {has("student.view") && (
              <section className="card" aria-labelledby="regs-title">
                <h2 id="regs-title">על מה נשענות תוכניות הפעולה</h2>
                <p>על חוזרי מנכ״ל, ובנוסף על תקנון בית הספר אם הועלה.</p>
                <p><Link href="/school" className="forward">לתקנון בית הספר</Link></p>
              </section>
            )}
            {!has("roles.manage") && manageCard}
          </div>
        </div>
      </main>
    </>
  );
}
