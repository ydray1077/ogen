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
    <form action={action} style={{ display: "grid", gap: 6 }}>
      <input type="hidden" name="student_id" value={studentId} />
      <input type="hidden" name="incident_id" value={incidentId} />
      {step && <input type="hidden" name="step_id" value={step.id} />}
      {/* key remounts the fields after a failed save, so they show what was typed rather than the reset value */}
      <textarea key={`t${state.tries ?? 0}`} name="text" required maxLength={2000} rows={3}
        defaultValue={state.text ?? step?.text} aria-label="מה נעשה" />
      <label style={{ display: "flex", gap: 6, alignItems: "center" }}>
        תאריך <input key={`d${state.tries ?? 0}`} type="date" name="taken_on" required max={today()}
          defaultValue={state.taken_on ?? step?.taken_on ?? today()} />
      </label>
      {state.error && <p className="banner bad" role="alert" style={{ margin: 0 }}>{state.error}</p>}
      <div style={{ display: "flex", gap: 6 }}>
        <button type="submit" className="small" disabled={pending}>{pending ? "שומר…" : "שמירה"}</button>
        <button type="button" className="secondary small" onClick={onDone}>ביטול</button>
      </div>
    </form>
  );
}

/** The "צעדים שננקטו" cell: the steps log for one entry and student, with add and edit. */
export default function StepsCell({ studentId, incidentId, steps, myId, canAdd, canEditAll }:
  { studentId: number; incidentId: number; steps: Step[]; myId: number; canAdd: boolean; canEditAll: boolean }) {
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const close = () => setEditing(null);
  return (
    <div style={{ display: "grid", gap: 6 }}>
      {steps.length === 0 && editing !== "new" && <span className="muted">לא תועדו צעדים</span>}
      {steps.map((s) => editing === s.id ? (
        <StepForm key={s.id} studentId={studentId} incidentId={incidentId} step={s} onDone={close} />
      ) : (
        <div key={s.id}>
          <span className="muted">{showDate(s.taken_on)} · {s.author_name}{s.updated_at ? " (נערך)" : ""}:</span>{" "}
          <span style={{ whiteSpace: "pre-wrap" }}>{s.text}</span>{" "}
          {(canEditAll || s.author_id === myId) && editing === null && (
            <button type="button" className="secondary small" onClick={() => setEditing(s.id)}>עריכה</button>
          )}
        </div>
      ))}
      {editing === "new" && <StepForm studentId={studentId} incidentId={incidentId} onDone={close} />}
      {canAdd && editing === null && (
        <div><button type="button" className="secondary small" onClick={() => setEditing("new")}>הוספת צעד</button></div>
      )}
    </div>
  );
}
