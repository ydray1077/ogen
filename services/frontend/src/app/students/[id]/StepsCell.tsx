"use client";
import { useActionState, useEffect, useState } from "react";
import type { Step } from "@/lib/records";
import { saveStep, type StepState } from "./actions";

const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Jerusalem" });
const showDate = (d: string) => new Date(`${d}T12:00:00`).toLocaleDateString("he-IL", { dateStyle: "short" });

function StepForm({ studentId, incidentId, step, onDone }:
  { studentId: number; incidentId: number; step?: Step; onDone: () => void }) {
  const [state, action, pending] = useActionState<StepState, FormData>(saveStep, {});
  useEffect(() => { if (state.ok) onDone(); }, [state.ok, onDone]);
  return (
    <form action={action} className="step-form">
      <input type="hidden" name="student_id" value={studentId} />
      <input type="hidden" name="incident_id" value={incidentId} />
      {step && <input type="hidden" name="step_id" value={step.id} />}
      {/* key remounts the fields after a failed save, so they show what was typed rather than the reset value */}
      <label>מה נעשה?
        <textarea key={`t${state.tries ?? 0}`} name="text" required maxLength={2000} rows={3}
          defaultValue={state.text ?? step?.text} placeholder="למשל: שיחת טלפון עם ההורים" />
      </label>
      <label>מתי
        <input key={`d${state.tries ?? 0}`} type="date" name="taken_on" required max={today()}
          defaultValue={state.taken_on ?? step?.taken_on ?? today()} className="date-field" />
      </label>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      <div className="actions">
        <button type="submit" className="small" disabled={pending} aria-busy={pending || undefined}>{pending ? "שומרים…" : "שמירת הצעד"}</button>
        <button type="button" className="secondary small" onClick={onDone}>ביטול</button>
      </div>
    </form>
  );
}

/** The "צעדים שננקטו" part of a log entry: the steps for one entry and student, with add and edit. */
export default function StepsCell({ studentId, incidentId, steps, myId, canAdd, canEditAll }:
  { studentId: number; incidentId: number; steps: Step[]; myId: number; canAdd: boolean; canEditAll: boolean }) {
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const close = () => setEditing(null);
  return (
    <div className="steps-cell">
      {steps.length === 0 && editing !== "new" && <p className="muted small">עדיין לא תועדו צעדים שננקטו.</p>}
      {steps.length > 0 && (
        <ul className="step-list">
          {steps.map((s) => editing === s.id ? (
            <li key={s.id}><StepForm studentId={studentId} incidentId={incidentId} step={s} onDone={close} /></li>
          ) : (
            <li key={s.id} className="step-row">
              <p>
                <span className="muted">{showDate(s.taken_on)} · {s.author_name}{s.updated_at ? " (נערך)" : ""}:</span>{" "}
                <span className="pre">{s.text}</span>
              </p>
              {(canEditAll || s.author_id === myId) && editing === null && (
                <button type="button" className="quiet small" onClick={() => setEditing(s.id)}>עריכה</button>
              )}
            </li>
          ))}
        </ul>
      )}
      {editing === "new" && <StepForm studentId={studentId} incidentId={incidentId} onDone={close} />}
      {canAdd && editing === null && (
        <div><button type="button" className="secondary small" onClick={() => setEditing("new")}>הוספת צעד שננקט</button></div>
      )}
    </div>
  );
}
