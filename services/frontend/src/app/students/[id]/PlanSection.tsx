"use client";
import { useActionState } from "react";
import { fmtDate, INCIDENT_TYPES } from "@/lib/labels";
import { inForce, planSteps, quoteParts, schoolSteps } from "@/lib/plan";
import type { ConflictSide, Plan, PlanLine } from "@/lib/records";
import { buildPlan, type BuildState } from "./actions";
import SourceButton from "./SourceButton";
import SourcesButton from "./SourcesButton";

const HATS: Record<string, string> = { authoritative: "סמכותי", responsible: "אחראי", therapeutic: "טיפולי" };
const HAT_ORDER = ["authoritative", "responsible", "therapeutic"];

function EntryLine({ l }: { l: PlanLine }) {
  if (!l.entry) return null;
  return (
    <p className="muted" style={{ margin: 0, fontSize: ".88rem" }}>
      בעקבות {l.entry.kind === "session" ? "שיחה" : "אירוע חריג"} מ-{new Date(l.entry.date).toLocaleDateString("he-IL")}
      {l.entry.kind !== "session" && l.entry.types.length > 0 && <> · {l.entry.types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</>}
    </p>
  );
}

function Quote({ side }: { side: ConflictSide }) {
  return (
    <blockquote className="quote">
      <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>
        {quoteParts(side.quote, side.highlights).map((p, i) => (p.mark ? <mark key={i} className="basis">{p.text}</mark> : <span key={i}>{p.text}</span>))}
      </p>
    </blockquote>
  );
}

export default function PlanSection({ studentId, plan, canBuild }: { studentId: number; plan: Plan | null; canBuild: boolean }) {
  const [state, action, pending] = useActionState<BuildState, FormData>(buildPlan, {});
  const steps = plan ? planSteps(plan.lines) : [];
  const school = plan ? schoolSteps(plan.lines) : [];
  const conflicts = plan?.school_conflicts ?? [];
  return (
    <section className="card" style={{ display: "grid", gap: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <h2 style={{ margin: 0 }}>תוכנית פעולה</h2>
        {canBuild && (
          <form action={action}>
            <input type="hidden" name="student_id" value={studentId} />
            <button type="submit" disabled={pending}>{pending ? "בונה תוכנית… (עד שתי דקות)" : plan ? "בניית תוכנית מעודכנת" : "בניית תוכנית פעולה"}</button>
          </form>
        )}
      </div>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      {!plan && <p className="muted">עדיין לא נבנתה תוכנית לתלמיד הזה.</p>}
      {plan && (
        <>
          <p className="muted">גרסה {plan.version} · {fmtDate(plan.created_at)}</p>
          <div style={{ display: "grid", gap: 8 }}>
            <h3 style={{ margin: 0 }}>המלצה</h3>
            {plan.recommendation ? (
              <div className="recommendation">
                <div className="chips">{plan.recommendation.hats.map((h) => <span key={h} className="chip">{HATS[h] ?? h}</span>)}</div>
                <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{plan.recommendation.text}</p>
                <div><SourcesButton sources={plan.recommendation.sources} /></div>
              </div>
            ) : (
              plan.lines.filter((l) => l.kind === "recommended").map((l, i) => (
                <div key={i} className="plan-line"><p style={{ margin: 0 }}>{l.text}</p><div><SourceButton line={l} /></div></div>
              ))
            )}
          </div>
          <details className="plan-steps">
            <summary>צעדים לפי חוזרי מנכ&quot;ל ({steps.length})</summary>
            {steps.length === 0 ? <p className="muted">לא נמצאו צעדים בחוזרים.</p> : (
              <ol style={{ display: "grid", gap: 8, margin: "8px 0 0", paddingInlineStart: 24 }}>
                {steps.map((l, i) => (
                  <li key={i} className="plan-line">
                    <p style={{ margin: 0, fontWeight: 500 }}>
                      <span className={l.kind === "must_not" ? "chip incident" : "chip"} style={{ marginInlineEnd: 6 }}>
                        {l.kind === "must_not" ? "אסור" : "חובה"}
                      </span>
                      {l.text}
                    </p>
                    <EntryLine l={l} />
                    <div><SourceButton line={l} /></div>
                  </li>
                ))}
              </ol>
            )}
          </details>
          {school.length > 0 && (
            <details className="plan-steps">
              <summary>צעדים לפי תקנון בית הספר ({school.length})</summary>
              <p className="muted" style={{ margin: "8px 0 0" }}>משלימים את חוזרי המנכ&quot;ל ואינם גוברים עליהם.</p>
              <ol style={{ display: "grid", gap: 8, margin: "8px 0 0", paddingInlineStart: 24 }}>
                {school.map((l, i) => (
                  <li key={i} className="plan-line">
                    <p style={{ margin: 0, fontWeight: 500 }}>
                      <span className="chip" style={{ marginInlineEnd: 6 }}>תקנון</span>{l.text}
                    </p>
                    <EntryLine l={l} />
                    <div><SourceButton line={l} /></div>
                  </li>
                ))}
              </ol>
            </details>
          )}
          {conflicts.length > 0 && (
            <div className="conflicts" role="note">
              <h3>סתירה עם תקנון בית הספר</h3>
              <p style={{ margin: 0 }}>
                {conflicts.length === 1 ? "נמצאה סתירה" : `נמצאו ${conflicts.length} סתירות`} בין תקנון בית הספר לחוזר המנכ&quot;ל.
                הצעדים נקבעו לפי חוזר המנכ&quot;ל, שגובר על התקנון.
              </p>
              {conflicts.map((c, i) => (
                <div key={i} className="conflict">
                  <p style={{ margin: 0, fontWeight: 500 }}>{c.note}</p>
                  <p className="muted" style={{ margin: 0 }}>בתקנון בית הספר{c.school.section_title ? ` (${c.school.section_title})` : ""}:</p>
                  <Quote side={c.school} />
                  <p className="muted" style={{ margin: 0 }}>
                    בחוזר מנכ&quot;ל {c.circular.circular_number}, סעיף {c.circular.section}
                    {c.circular.effective_date ? ` (בתוקף מ־${inForce(c.circular.effective_date)})` : ""}:
                  </p>
                  <Quote side={c.circular} />
                </div>
              ))}
            </div>
          )}
          {plan.lines.some((l) => l.kind === "draft") && (
            <details>
              <summary>טיוטות לפי טונציה</summary>
              <div style={{ display: "grid", gap: 8, marginTop: 8 }}>
                {plan.lines.filter((l) => l.kind === "draft")
                  .sort((a, b) => HAT_ORDER.indexOf(a.hat ?? "") - HAT_ORDER.indexOf(b.hat ?? ""))
                  .map((l, i) => (
                    <div key={i} className="plan-line">
                      <p style={{ margin: 0 }}><span className="chip" style={{ marginInlineEnd: 6 }}>{HATS[l.hat ?? ""] ?? l.hat}</span>{l.text}</p>
                      <div><SourceButton line={l} /></div>
                    </div>
                  ))}
              </div>
            </details>
          )}
          {plan.removed_lines > 0 && <p className="muted">{plan.removed_lines} שורות הוסרו כי לא נמצא להן מקור מתאים</p>}
          {plan.not_found_types.length > 0 && (
            <p className="muted">לא נמצא חוזר עבור: {plan.not_found_types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</p>
          )}
        </>
      )}
    </section>
  );
}
