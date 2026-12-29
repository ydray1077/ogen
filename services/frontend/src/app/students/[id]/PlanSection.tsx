"use client";
import Link from "next/link";
import { useActionState } from "react";
import { fmtDate, INCIDENT_TYPES } from "@/lib/labels";
import { inForce, planSteps, quoteParts, schoolSteps, stepGroups, tidyParts } from "@/lib/plan";
import type { ConflictSide, Plan, PlanLine } from "@/lib/records";
import { buildPlan, type BuildState } from "./actions";
import SourceButton from "./SourceButton";
import ToneDial from "./ToneDial";

function EntryLine({ l }: { l: PlanLine }) {
  if (!l.entry) return null;
  return (
    <p className="plan-entry">
      בעקבות {l.entry.kind === "session" ? "שיחה" : "אירוע חריג"} מ־{new Date(l.entry.date).toLocaleDateString("he-IL")}
      {l.entry.kind !== "session" && l.entry.types.length > 0 && <> · {l.entry.types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</>}
    </p>
  );
}

function Quote({ side }: { side: ConflictSide }) {
  return (
    <blockquote className="quote">
      <p className="pre">
        {tidyParts(quoteParts(side.quote, side.highlights)).map((p, i) => (p.mark ? <mark key={i} className="basis">{p.text}</mark> : <span key={i}>{p.text}</span>))}
      </p>
    </blockquote>
  );
}

function StepList({ lines, regs = false, start = 1 }: { lines: PlanLine[]; regs?: boolean; start?: number }) {
  return (
    <ol className="plan-list" start={start}>
      {lines.map((l, i) => (
        <li key={i} className="plan-line">
          <p className="plan-text">
            {regs ? <span className="chip regs">תקנון</span>
              : <span className={l.kind === "must_not" ? "chip incident must-not" : "chip"}>{l.kind === "must_not" ? "אסור" : "חובה"}</span>}
            {l.text}
          </p>
          <EntryLine l={l} />
          <div><SourceButton line={l} /></div>
        </li>
      ))}
    </ol>
  );
}

export default function PlanSection({ studentId, plan, canBuild }: { studentId: number; plan: Plan | null; canBuild: boolean }) {
  const [state, action, pending] = useActionState<BuildState, FormData>(buildPlan, {});
  const steps = plan ? planSteps(plan.lines) : [];
  const school = plan ? schoolSteps(plan.lines) : [];
  const conflicts = plan?.school_conflicts ?? [];
  return (
    <section className="card anchor-target" id="plan" aria-labelledby="plan-title">
      <div className="card-header">
        <h2 id="plan-title">תוכנית פעולה</h2>
        {canBuild && (
          <form action={action} className="build-form">
            <input type="hidden" name="student_id" value={studentId} />
            <button type="submit" className={plan ? "secondary" : undefined} disabled={pending} aria-busy={pending || undefined}>
              {pending ? "בונה תוכנית… (עד שתי דקות)" : plan ? "בניית תוכנית מעודכנת" : "בניית תוכנית פעולה"}
            </button>
            {plan && !pending && <span className="field-help">בונה גרסה חדשה לפי כל מה שתועד עד עכשיו.</span>}
          </form>
        )}
        {plan && <p className="card-sub">גרסה {plan.version} · נבנתה ב־{fmtDate(plan.created_at)}</p>}
      </div>
      {pending && (
        <p className="banner info" role="status">בונים את התוכנית לפי התיק, חוזרי המנכ״ל ותקנון בית הספר. אפשר להישאר בדף.</p>
      )}
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      {!plan && (
        <div className="empty">
          <p className="empty-title">עדיין לא נבנתה תוכנית לתלמיד הזה.</p>
          <p>{canBuild ? "לחצו \"בניית תוכנית פעולה\". הבנייה לוקחת עד שתי דקות."
            : "בניית תוכנית שמורה לאנשי צוות עם הרשאת \"בניית תוכנית פעולה\"."}</p>
        </div>
      )}
      {plan && (
        <>
          <div className="plan-block">
            <h3>המלצה</h3>
            {plan.recommendation ? (
              <>
                <p className="field-help">ההמלצה זמינה בארבע גישות: כללית, סמכותית, אחראית וטיפולית.</p>
                <ToneDial key={plan.id} plan={{ ...plan, recommendation: plan.recommendation }} />
              </>
            ) : (
              plan.lines.filter((l) => l.kind === "recommended").map((l, i) => (
                <div key={i} className="plan-line"><p>{l.text}</p><div><SourceButton line={l} /></div></div>
              ))
            )}
          </div>
          <details className="plan-steps" open>
            <summary>צעדים לפי חוזרי מנכ״ל ({steps.length})</summary>
            {steps.length === 0 ? <p className="muted">לא נמצאו בחוזרי המנכ״ל צעדים שמתאימים למקרה.</p> : stepGroups(steps).map((g) => (
              <div key={g.start} className="plan-when">
                {g.title && <h4>{g.title}</h4>}
                <StepList lines={g.steps} start={g.start} />
              </div>
            ))}
          </details>
          {school.length > 0 && (
            <details className="plan-steps" open>
              <summary>צעדים לפי תקנון בית הספר ({school.length})</summary>
              <p className="muted">
                משלימים את חוזרי המנכ״ל ואינם גוברים עליהם. <Link href="/school">מה זה תקנון בית הספר?</Link>
              </p>
              <StepList lines={school} regs />
            </details>
          )}
          {conflicts.length > 0 && (
            <div className="conflicts" role="note" aria-labelledby="conflicts-title">
              <h3 id="conflicts-title">סתירה עם תקנון בית הספר</h3>
              <p>
                {conflicts.length === 1 ? "נמצאה סתירה" : `נמצאו ${conflicts.length} סתירות`} בין תקנון בית הספר לחוזר המנכ״ל.
                הצעדים נקבעו לפי חוזר המנכ״ל, שגובר על התקנון. אין צורך בפעולה: התוכנית כבר פועלת לפי החוזר.
              </p>
              <details className="conflict-details">
                <summary>{conflicts.length === 1 ? "הצגת הסתירה והציטוטים" : "הצגת הסתירות והציטוטים"}</summary>
                {conflicts.map((c, i) => (
                  <div key={i} className="conflict">
                    <p className="conflict-note">{c.note}</p>
                    <p className="muted">בתקנון בית הספר{c.school.section_title ? ` (${c.school.section_title})` : ""}:</p>
                    <Quote side={c.school} />
                    <p className="muted">
                      בחוזר מנכ״ל {c.circular.circular_number}, סעיף {c.circular.section}
                      {c.circular.effective_date ? ` (בתוקף מ־${inForce(c.circular.effective_date)})` : ""}:
                    </p>
                    <Quote side={c.circular} />
                  </div>
                ))}
              </details>
            </div>
          )}
          {plan.removed_lines > 0 && (
            <p className="muted small">
              המערכת השמיטה {plan.removed_lines === 1 ? "הצעה אחת" : `${plan.removed_lines} הצעות`} שלא נמצא להן מקור או שלא התאימו לאירוע.
            </p>
          )}
          {plan.not_found_types.length > 0 && (
            <p className="muted small">לא נמצא חוזר מנכ״ל שעוסק ב: {plan.not_found_types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}.</p>
          )}
        </>
      )}
    </section>
  );
}
