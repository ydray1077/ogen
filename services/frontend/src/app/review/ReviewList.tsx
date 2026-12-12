"use client";
import Link from "next/link";
import { useState } from "react";
import { useFormStatus } from "react-dom";
import RiskBadge from "@/components/RiskBadge";
import { DIMENSIONS, fmtDate, whyText } from "@/lib/labels";
import type { QueueItem } from "@/lib/records";
import { withKept } from "@/lib/review";
import { retryAssessment } from "./actions";
import ReviewForm from "./ReviewForm";

function RetryButton() {
  const { pending } = useFormStatus();
  return (
    <button type="submit" className="secondary" disabled={pending} aria-busy={pending || undefined}>
      {pending ? "מעריכים…" : "הערכה מחדש"}
    </button>
  );
}

/** An assessment the system could not finish: a plain explanation and a re-run. */
function Failed({ a, onStart }: { a: QueueItem; onStart: () => void }) {
  const [sent, setSent] = useState(false);
  if (sent) {
    return (
      <p className="banner ok" role="status">
        ההערכה הופעלה מחדש. המערכת מעריכה עכשיו (עד שתי דקות), וההערכה תחזור לתור הבדיקה כשתהיה מוכנה.
      </p>
    );
  }
  return (
    <div className="review-failed">
      <p><span className="badge warn">ההערכה לא הושלמה</span></p>
      <p>המערכת לא הצליחה להעריך את התיעוד הזה, בדרך כלל בגלל תקלה זמנית. אפשר להפעיל את ההערכה מחדש.</p>
      <form action={async (form: FormData) => { await retryAssessment(form); setSent(true); }} onSubmit={onStart} className="actions">
        <input type="hidden" name="id" value={a.id} />
        <RetryButton />
      </form>
    </div>
  );
}

function Dimensions({ a }: { a: QueueItem }) {
  if (!a.dimensions) return null;
  return (
    <details className="review-dims">
      <summary>כל הממדים והציטוטים</summary>
      <table className="dims-table">
        <thead>
          <tr><th scope="col">ממד</th><th scope="col">ציון</th><th scope="col">על מה זה נשען</th></tr>
        </thead>
        <tbody>
          {Object.entries(a.dimensions).map(([k, d]) => (
            <tr key={k}>
              <td className="dim-name">{DIMENSIONS[k] ?? k}</td>
              <td className="num dim-score">ציון {d.score} מתוך 3</td>
              <td className="dim-basis">{d.source === "code" ? <span className="muted">חושב מהתיעוד בתיק</span>
                : d.unsupported ? <span className="muted">לא נמצא ציטוט תומך</span>
                : (d.quotes ?? []).map((q, i) => <div key={i}>״{q}״</div>)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

/** The review queue's cards. A card whose decision was just sent stays (with its success message) until the next
 *  page load, although the refreshed queue from the server no longer has it. */
export default function ReviewList({ items }: { items: QueueItem[] }) {
  const [kept, setKept] = useState<QueueItem[]>([]);
  const keep = (a: QueueItem) => setKept((k) => (k.some((x) => x.id === a.id) ? k : [...k, a]));
  const shown = withKept(items, kept);

  if (shown.length === 0) {
    return (
      <section className="card">
        <div className="empty">
          <span className="empty-icon" aria-hidden="true">✓</span>
          <p className="empty-title">אין כרגע הערכות שממתינות לבדיקה.</p>
          <p><Link href="/students?attention=1" className="forward">לתלמידים שדורשים תשומת לב</Link></p>
        </div>
      </section>
    );
  }

  return (
    <ol className="review-list">
      {shown.map((a) => (
        <li key={a.id}>
          <article className={a.status === "failed" ? "card review-card is-failed" : "card review-card"} aria-labelledby={`student-${a.id}`}>
            <div className="review-head">
              <h2 className="review-name" id={`student-${a.id}`}>
                <Link href={`/students/${a.student_id}`}>{a.student_name}</Link> <span className="muted">· {a.class_name}</span>
              </h2>
              <span className="row-meta">{a.kind === "session" ? "אחרי שיחה" : "אחרי אירוע חריג"} · {fmtDate(a.created_at)}</span>
            </div>
            {a.status === "failed" ? <Failed a={a} onStart={() => keep(a)} /> : (
              <>
                <p className="chips">
                  <span className="suggestion"><span>הצעת המערכת:</span> <RiskBadge level={a.level} /></span>
                  {a.escalate && <span className="badge warn">המערכת ממליצה להסלים להנהלה</span>}
                </p>
                {a.why && a.why.length > 0 && (
                  <div className="review-why">
                    <h3>למה סומן</h3>
                    <ul className="why-list">
                      {a.why.map((w, i) => <li key={i}><strong>{DIMENSIONS[w.dimension] ?? w.dimension}:</strong> {whyText(w.text)}</li>)}
                    </ul>
                  </div>
                )}
                <Dimensions a={a} />
                <ReviewForm id={a.id} level={a.level ?? 1} escalate={Boolean(a.escalate)} studentId={a.student_id}
                  studentName={a.student_name} onStart={() => keep(a)} />
              </>
            )}
          </article>
        </li>
      ))}
    </ol>
  );
}
