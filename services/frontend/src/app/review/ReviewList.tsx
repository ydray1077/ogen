"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useFormStatus } from "react-dom";
import RiskBadge from "@/components/RiskBadge";
import { DIMENSIONS, fmtDate, levelLabel, whyParts } from "@/lib/labels";
import type { QueueItem } from "@/lib/records";
import { fileLevel, moreText, PAGE, siblingNote, splitQueue, withKept, type Outcome } from "@/lib/review";
import { reveal } from "@/lib/reveal";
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

/** The result of a decision, at the top of its card (in place of the decision box), brought into view. */
function OutcomeBanner({ a, outcome }: { a: QueueItem; outcome: Outcome }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { reveal(box.current); }, [outcome]);
  if (!outcome.ok) {
    return <div className="banner bad review-done reveal-target" role="alert" ref={box} tabIndex={-1}><p>{outcome.message}</p></div>;
  }
  return (
    <div className="banner ok review-done reveal-target" role="status" ref={box} tabIndex={-1}>
      <p>
        <strong>{outcome.changed ? "השינוי נשמר." : "ההערכה אושרה."}</strong>{" "}
        רמת הסיכון של {a.student_name} עודכנה ל&quot;{levelLabel(outcome.level)}&quot;.
      </p>
      {outcome.newEscalation && <p>נשלחה התראת הסלמה להנהלה.</p>}
      <p><Link href={`/students/${a.student_id}`} className="forward">לתיק התלמיד</Link></p>
    </div>
  );
}

function Card({ a, current, note, onStart, onSaved }: {
  a: QueueItem; current: number | null | undefined; note: string | null; onStart: () => void;
  /** Called with the level a successful save wrote to the student's file. */
  onSaved: (level: number) => void;
}) {
  const failed = a.status === "failed";
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  return (
    <article id={`assessment-${a.id}`} className={failed ? "card review-card is-failed" : a.escalate ? "card review-card is-escalated" : "card review-card"}
      aria-labelledby={`student-${a.id}`}>
      <div className="review-head">
        <h2 className="review-name" id={`student-${a.id}`}>
          <Link href={`/students/${a.student_id}`} id={`card-link-${a.id}`}>{a.student_name}</Link> <span className="muted">· {a.class_name}</span>
        </h2>
        <span className="row-meta">{a.kind === "session" ? "אחרי שיחה" : "אחרי אירוע חריג"} · {fmtDate(a.created_at)}</span>
      </div>
      {outcome && <OutcomeBanner a={a} outcome={outcome} />}
      {failed ? <Failed a={a} onStart={onStart} /> : (
        <>
          <p className="chips">
            <span className="suggestion"><span>הצעת המערכת:</span> <RiskBadge level={a.level} /></span>
            {current !== undefined && <span className="suggestion"><span>הרמה הנוכחית בתיק:</span> <RiskBadge level={current} /></span>}
            {a.escalate && <span className="badge warn">המלצה להסלמה</span>}
          </p>
          {note && !outcome && <p className="field-help">{note}</p>}
          {a.why && a.why.length > 0 && (
            <div className="review-why">
              <h3>{a.level === 1 ? "על מה ההערכה נשענת" : "למה סומן"}</h3>
              <ul className="why-list">
                {a.why.map((w, i) => {
                  const p = whyParts(w);
                  return <li key={i}><strong>{p.label}:</strong> {p.quoted ? `״${p.text}״` : p.text}</li>;
                })}
              </ul>
            </div>
          )}
          <Dimensions a={a} />
          {!outcome && (
            <ReviewForm id={a.id} level={a.level ?? 1} escalate={Boolean(a.escalate)} current={current}
              onStart={onStart} onOutcome={(o) => { setOutcome(o); if (o.ok) onSaved(o.level); }} />
          )}
        </>
      )}
    </article>
  );
}

/** The review queue's cards: the waiting ones (ten at first, more on request) and, apart at the bottom, the
 *  failed ones. A card whose decision was just sent stays in its place (with its success message) until the next
 *  page load, although the refreshed queue from the server no longer has it. `levels` is the level now in each
 *  student's file, or null when it could not be loaded. */
export default function ReviewList({ items, levels }: { items: QueueItem[]; levels: Record<number, number | null> | null }) {
  const [kept, setKept] = useState<QueueItem[]>([]);
  // The cards' order on the screen when the last decision was sent: kept cards go back exactly there.
  const [order, setOrder] = useState<number[]>([]);
  const [limit, setLimit] = useState(PAGE);
  const [focusId, setFocusId] = useState<number | null>(null);
  // The level each save on this page wrote to a student's file, so no card of that student shows the old one.
  const [saved, setSaved] = useState<Record<number, number>>({});
  const all = withKept(items, kept, order);
  const keep = (a: QueueItem) => {
    setOrder(all.map((x) => x.id));
    setKept((k) => (k.some((x) => x.id === a.id) ? k : [...k, a]));
  };
  const { waiting, failed } = splitQueue(all);
  // Only the server's waiting items count for "several assessments of one student" (a kept card is already decided).
  const serverWaiting = splitQueue(items).waiting;
  const current = (a: QueueItem) => fileLevel(levels, saved, a.student_id);
  const onSaved = (a: QueueItem) => (level: number) => setSaved((s) => ({ ...s, [a.student_id]: level }));

  // After "show more", the first new card's name gets the focus, so keyboard users continue from there.
  useEffect(() => {
    if (focusId !== null) document.getElementById(`card-link-${focusId}`)?.focus();
  }, [focusId]);

  const shown = waiting.slice(0, limit);
  const remaining = waiting.length - shown.length;
  const more = moreText(remaining);

  return (
    <>
      {waiting.length === 0 ? (
        <section className="card">
          <div className="empty">
            <span className="empty-icon" aria-hidden="true">✓</span>
            <p className="empty-title">אין כרגע הערכות שממתינות לבדיקה.</p>
            <p><Link href="/students?attention=1" className="forward">לתלמידים שדורשים תשומת לב</Link></p>
          </div>
        </section>
      ) : (
        <ol className="review-list">
          {shown.map((a) => (
            <li key={a.id}>
              <Card a={a} current={current(a)} note={siblingNote(serverWaiting, a)} onStart={() => keep(a)}
                onSaved={onSaved(a)} />
            </li>
          ))}
        </ol>
      )}
      {remaining > 0 && (
        <div className="more-row">
          <button type="button" className="secondary" onClick={() => { setFocusId(waiting[limit]?.id ?? null); setLimit((l) => l + PAGE); }}>
            {more.button}
          </button>
          <p className="row-meta">{more.rest}</p>
        </div>
      )}
      {failed.length > 0 && (
        <details className="card failed-section">
          <summary>הערכות שלא הושלמו ({failed.length})</summary>
          <p className="card-sub">
            המערכת לא הצליחה להעריך את התיעוד, בדרך כלל בגלל תקלה זמנית. הערכה שלא הושלמה לא נספרת בין ההערכות
            הממתינות. אחרי &quot;הערכה מחדש&quot; היא חוזרת לתור כשהיא מוכנה.
          </p>
          <ol className="review-list">
            {failed.map((a) => (
              <li key={a.id}><Card a={a} current={current(a)} note={null} onStart={() => keep(a)} onSaved={onSaved(a)} /></li>
            ))}
          </ol>
        </details>
      )}
    </>
  );
}
