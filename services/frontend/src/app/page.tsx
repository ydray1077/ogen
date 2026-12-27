import type { Metadata } from "next";
import Link from "next/link";
import Nav from "@/components/Nav";
import RiskBadge from "@/components/RiskBadge";
import { currentUser } from "@/lib/auth";
import { attempt, openAlerts, reviewQueue, type Loaded } from "@/lib/data";
import { ALERT_KIND, alertReason, alertStudentLinks, isUrgent, redFlagsInQueue } from "@/lib/alerts";
import { attentionStudents, panelTitle, reviewHref, showsReviewNote, sortAlerts, sortQueue, waitingOnly } from "@/lib/home";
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

/** A panel's title: the count, large, as part of the sentence it counts. */
function PanelTitle({ id, title }: { id: string; title: ReturnType<typeof panelTitle> }) {
  return (
    <h2 id={id} className="panel-title">
      {title.count !== null && <><span className="panel-count">{title.count}</span>{" "}</>}
      {title.text}
    </h2>
  );
}

/** Where a clickable row leads. Always visible, since touch screens have no hover; the row's link has its own name. */
function Go({ text }: { text: string }) {
  return <span className="row-go" aria-hidden="true">{text} ←</span>;
}

function AttentionCard({ students }: { students: Loaded<Student[]> }) {
  const list = students.ok ? attentionStudents(students.data) : [];
  const title = panelTitle(list.length, "תלמידים שדורשים תשומת לב", "תלמיד אחד דורש תשומת לב", "תלמידים דורשים תשומת לב");
  return (
    <section className={list.some((s) => s.level === 4) ? "card is-urgent" : "card"} id="attention" aria-labelledby="attention-title">
      <div className="card-header">
        <PanelTitle id="attention-title" title={title} />
        {list.length > 0 && <p className="card-sub">לחצו על תלמיד כדי לפתוח את התיק שלו ולראות למה סומן.</p>}
      </div>
      {!students.ok ? <LoadError /> : list.length === 0 ? <Empty text={"אין כרגע תלמידים ברמת \"בסיכון\" ומעלה."} /> : (
        <ul className="link-rows">
          {list.slice(0, ATTENTION_ROWS).map((s) => (
            <li key={s.id} className="link-row-item">
              <div className="row-line">
                <Link href={`/students/${s.id}`} className="row-link">{s.name}</Link>
                <span className="row-meta">{s.class_name}</span>
                <RiskBadge level={s.level} />
                {s.level_since && <span className="row-meta">מאז {fmtDay(s.level_since)}</span>}
              </div>
              <Go text="לתיק" />
            </li>
          ))}
        </ul>
      )}
      {students.ok && (
        <p className="actions">
          {list.length > ATTENTION_ROWS && (
            <Link href="/students?attention=1" className="button">לכל {list.length} התלמידים שדורשים תשומת לב</Link>
          )}
          <Link href="/students" className="button secondary">לכל התלמידים בבית הספר ({students.data.length})</Link>
        </p>
      )}
    </section>
  );
}

/** `flags`: open red flags that wait at the top of this user's review queue (the menu counts them with it). */
function ReviewCard({ queue, flags }: { queue: Loaded<QueueItem[]>; flags: number }) {
  // Failed assessments are not waiting for a decision: counted apart, and not in the preview.
  const items = queue.ok ? sortQueue(waitingOnly(queue.data)) : [];
  const failed = queue.ok ? queue.data.length - items.length : 0;
  const title = panelTitle(items.length, "הערכות שממתינות לבדיקה", "הערכה אחת ממתינה לבדיקה", "הערכות ממתינות לבדיקה");
  return (
    <section className="card" id="review" aria-labelledby="review-title">
      <div className="card-header">
        <PanelTitle id="review-title" title={title} />
      </div>
      {!queue.ok ? <LoadError /> : items.length === 0 ? <Empty text="אין הערכות שממתינות לבדיקה." /> : (
        <>
          <Link href="/review" className="button big">להתחיל לבדוק</Link>
          {items.length > 1 && <h3>הדחופות ביותר</h3>}
          <ul className="link-rows">
            {items.slice(0, PREVIEW_ROWS).map((a) => (
              <li key={a.id} className="link-row-item">
                <div className="row-text">
                  <p className="row-line">
                    <Link href={reviewHref(a.id)} className="row-link">{a.student_name}</Link>
                    <span className="row-meta">{a.class_name}</span>
                    <Go text="לבדיקה" />
                  </p>
                  <p>הצעת המערכת: {levelLabel(a.level)}</p>
                  {a.escalate && <p><span className="badge warn">המלצה להסלמה</span></p>}
                  {a.why && a.why.length > 0 && <p className="row-meta">{whyLine(a.why[0])}</p>}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
      {flags > 0 && (
        <ul className="link-rows">
          <li className="link-row-item is-flag">
            <Link href="/review#flags-title" className="row-link">
              {queue.ok && items.length > 0 && "ועוד "}{countText(flags, "דגל אדום אחד", "דגלים אדומים")}
            </Link>
            <Go text="לצפייה" />
          </li>
        </ul>
      )}
      {failed > 0 && (
        <p className="card-sub">
          {failedText(failed)}. אפשר להפעיל {failed === 1 ? "אותה" : "אותן"} מחדש בתחתית הדף <Link href="/review">הערכות ואירועים</Link>.
        </p>
      )}
    </section>
  );
}

function AlertBadge({ a }: { a: Alert }) {
  const cls = isUrgent(a) ? "badge flag" : a.kind === "escalation" ? "badge warn" : "badge";
  return <span className={cls}>{ALERT_KIND[a.kind] ?? a.kind}</span>;
}

function AlertsCard({ alerts, canRules }: { alerts: Loaded<Alert[]>; canRules: boolean }) {
  const items = alerts.ok ? sortAlerts(alerts.data) : [];
  const flags = items.filter((a) => a.kind === "red_flag").length;
  const title = panelTitle(items.length, "התראות פתוחות", "התראה פתוחה אחת", "התראות פתוחות");
  return (
    <section className={flags > 0 ? "card is-urgent" : "card"} id="alerts" aria-labelledby="alerts-title">
      <div className="card-header">
        <PanelTitle id="alerts-title" title={title} />
        {flags > 0 && <p className="card-sub">מהן {countText(flags, "דגל אדום אחד", "דגלים אדומים")}</p>}
      </div>
      {!alerts.ok ? <LoadError /> : items.length === 0 ? <Empty text="אין התראות פתוחות." /> : (
        <ul className="link-rows">
          {items.slice(0, PREVIEW_ROWS).map((a) => {
            const links = alertStudentLinks(a);
            // About one student: the whole row leads to the file. About several: a link for each.
            const single = links.length === 1;
            return (
              <li key={a.id} className={single ? "link-row-item" : "link-row-item is-plain"}>
                <div className="row-text">
                  <p className="row-line"><AlertBadge a={a} /><span className="row-meta">{fmtDate(a.created_at)}</span></p>
                  <p>{alertReason(a.reason)}</p>
                  {links.length > 0
                    ? <p className="link-row">{links.map((l) => <Link key={l.href} href={l.href} className={single ? "row-link forward" : "forward"}>{l.label}</Link>)}</p>
                    : a.kind === "red_flag" && <p className="row-meta">הדגל נשלח על התיעוד עצמו. התיעוד מסומן &quot;דגל אדום&quot; ביומן של כל תלמיד שמופיע בו.</p>}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <p className="actions">
        <Link href="/alerts" className="button">לכל ההתראות</Link>
        {canRules && <Link href="/settings/alerts" className="button secondary">כללי ההתראה שלי</Link>}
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
    seeAlerts || (has("assessment.review") && has("alerts.red_flag")) ? attempt(() => openAlerts(me.staff_id)) : null,
  ]);
  const queueFlags = alerts?.ok ? redFlagsInQueue(me.permissions, alerts.data).length : 0;

  return (
    <>
      <Nav me={me} />
      <main className="home">
        <header className="page-header">
          <div className="page-header-text">
            <h1>שלום, {me.name}</h1>
            <p className="page-sub">{me.role}</p>
          </div>
        </header>

        {has("roles.manage") && <ManageCard />}

        <div className="grid-2 home-panels">
          <div className="stack">
            {students && <AttentionCard students={students} />}
          </div>
          <div className="stack">
            {queue && <ReviewCard queue={queue} flags={queueFlags} />}
            {showsReviewNote(me.permissions) && <ReviewNote role={me.role} />}
            {seeAlerts && alerts && <AlertsCard alerts={alerts} canRules={has("alerts.member")} />}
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
