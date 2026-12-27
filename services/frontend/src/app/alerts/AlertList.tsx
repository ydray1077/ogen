"use client";
import Link from "next/link";
import { useState } from "react";
import { ALERT_KIND, alertBadgeClass, alertReason, alertStudentLinks, isUrgent } from "@/lib/alerts";
import { fmtDate } from "@/lib/labels";
import { sortAlerts } from "@/lib/home";
import type { Alert } from "@/lib/records";
import CloseForm from "./CloseForm";

const NO_STUDENT = "הדגל נשלח על התיעוד עצמו. התיעוד מסומן \"דגל אדום\" ביומן של כל תלמיד שמופיע בו.";

function AlertCard({ a, closed, canReview, age, onClosed }: {
  a: Alert; closed: boolean; canReview: boolean; age: string | null; onClosed: () => void;
}) {
  const links = alertStudentLinks(a);
  const flag = a.kind === "red_flag";
  return (
    <article className={isUrgent(a) ? "card alert-card is-urgent" : "card alert-card"} aria-labelledby={`alert-${a.id}`}>
      <p className="row-line" id={`alert-${a.id}`}>
        <span className={isUrgent(a) ? "badge flag" : alertBadgeClass(a.kind)}>{ALERT_KIND[a.kind] ?? a.kind}</span>
        {a.kind === "escalation" && a.level === 4 && <span className="badge flag">חייב התערבות</span>}
        <span className="row-meta">{fmtDate(a.created_at)}{age && <> · <span className="alert-age">{age}</span></>}</span>
      </p>
      <p className="alert-reason">{alertReason(a.reason)}</p>
      {links.length > 0
        ? <p className="link-row">{links.map((l) => <Link key={l.href} href={l.href} className="forward">{l.label}</Link>)}</p>
        : flag && <p className="card-sub">{NO_STUDENT}</p>}
      {a.kind === "escalation" && (canReview
        ? <p><Link href="/review" className="forward">לדף &quot;הערכות ואירועים&quot;</Link></p>
        : <p className="card-sub">את ההערכה בודקים אנשי צוות עם הרשאת &apos;בדיקת הערכות&apos;.</p>)}
      {flag && (closed
        ? <p className="banner ok" role="status">הדגל נסגר אצל כל מי שקיבל אותו.</p>
        : canReview ? <CloseForm id={a.id} onClosed={onClosed} />
        : <p className="card-sub">סגירת דגל אדום נעשית בידי אנשי צוות שקיבלו הרשאת &apos;בדיקת הערכות&apos;.</p>)}
    </article>
  );
}

/** The open alerts, red flags first. Closing a red flag and the review queue link need "assessment.review". A red flag just closed here stays in its place, with the success message,
 *  until the next page load (the refreshed list from the server no longer has it). `ages` (from the server) holds
 *  each alert's age in words, or null when it is a week old or less. */
export default function AlertList({ alerts, canReview, canRules, ages }: {
  alerts: Alert[]; canReview: boolean; canRules: boolean; ages: Record<number, string | null>;
}) {
  const [closed, setClosed] = useState<Alert[]>([]);
  const ids = new Set(alerts.map((a) => a.id));
  const gone = closed.filter((c) => !ids.has(c.id));
  // Closed cards keep their place: red flags first, then newest first.
  const shown = sortAlerts([...alerts, ...gone]);

  if (shown.length === 0) {
    return (
      <section className="card">
        <div className="empty">
          <span className="empty-icon" aria-hidden="true">✓</span>
          <p className="empty-title">אין התראות פתוחות.</p>
          {canRules && (
            <>
              <p>רוצים התראה על מצב מסוים? הגדירו כלל התראה אישי.</p>
              <p><Link href="/settings/alerts" className="forward">לכללי ההתראה שלי</Link></p>
            </>
          )}
        </div>
      </section>
    );
  }
  return (
    <ul className="alert-list">
      {shown.map((a) => (
        <li key={a.id}>
          <AlertCard a={a} closed={closed.some((c) => c.id === a.id)} canReview={canReview} age={ages[a.id] ?? null}
            onClosed={() => setClosed((c) => (c.some((x) => x.id === a.id) ? c : [...c, a]))} />
        </li>
      ))}
    </ul>
  );
}
