import Link from "next/link";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { DIMENSIONS, EMOTIONS, fmtDate, LEVELS } from "@/lib/labels";
import { call, type QueueItem } from "@/lib/records";
import { retryAssessment } from "./actions";
import ReviewForm from "./ReviewForm";

export default async function ReviewQueue() {
  const me = await currentUser();
  if (!me.permissions.includes("assessment.review")) {
    return (<><Nav me={me} /><main><p className="banner bad">אין לך הרשאה לפעולה הזו</p></main></>);
  }
  const items = await call<QueueItem[]>("/review/queue", { staffId: me.staff_id });
  return (
    <>
      <Nav me={me} />
      <main>
        <h1>תור בדיקה</h1>
        <p className="muted">הערכות שה-AI הציע וממתינות לאישור או לשינוי של איש מקצוע. רמת התלמיד משתנה רק אחרי הבדיקה.</p>
        {items.length === 0 && <p className="muted">אין הערכות שממתינות לבדיקה.</p>}
        {items.map((a) => (
          <article key={a.id} className="card" style={{ display: "grid", gap: 10 }}>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
              <strong><Link href={`/students/${a.student_id}`}>{a.student_name}</Link> · {a.class_name}</strong>
              <span className="muted">{a.kind === "session" ? "אחרי שיחה" : "אחרי אירוע חריג"} · {fmtDate(a.created_at)}</span>
            </div>
            {a.status === "failed" ? (
              <form action={retryAssessment} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <span className="flag">ההערכה נכשלה</span>
                <input type="hidden" name="id" value={a.id} />
                <button type="submit" className="secondary">נסה שוב</button>
              </form>
            ) : (
              <>
                <div>
                  <span className="chip">הצעת AI: {a.level} · {LEVELS[a.level ?? 1]}</span>{" "}
                  {a.escalate && <span className="chip incident">הוסלם להנהלה</span>}{" "}
                  {a.suggested_emotion && <span className="chip">מצב רגשי משוער: {EMOTIONS[a.suggested_emotion] ?? a.suggested_emotion}</span>}
                </div>
                {a.why && a.why.length > 0 && (
                  <div>
                    <h3 style={{ margin: "4px 0" }}>למה סומן</h3>
                    <ul style={{ margin: 0 }}>
                      {a.why.map((w, i) => <li key={i}><strong>{DIMENSIONS[w.dimension] ?? w.dimension}:</strong> {w.text}</li>)}
                    </ul>
                  </div>
                )}
                {a.dimensions && (
                  <details>
                    <summary>כל הממדים</summary>
                    <table>
                      <tbody>
                        {Object.entries(a.dimensions).map(([k, d]) => (
                          <tr key={k}>
                            <td>{DIMENSIONS[k] ?? k}</td>
                            <td className="num">{d.score}/3</td>
                            <td>{d.source === "code" ? <span className="muted">חושב מהנתונים</span>
                              : d.unsupported ? <span className="muted">לא נמצא ציטוט תומך</span>
                              : (d.quotes ?? []).map((q, i) => <div key={i}>״{q}״</div>)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </details>
                )}
                <ReviewForm id={a.id} level={a.level ?? 1} escalate={Boolean(a.escalate)} />
              </>
            )}
          </article>
        ))}
      </main>
    </>
  );
}
