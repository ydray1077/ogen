"use client";
import Link from "next/link";
import { startTransition, useActionState, useRef, useState, type FormEvent } from "react";
import { LEVELS, levelLabel, levelOption } from "@/lib/labels";
import { lowerWarning } from "@/lib/review";
import { reviewAssessment, type ReviewState } from "./actions";

/** "ההחלטה שלך": confirm the system's suggestion, or change the level or the escalation (with a reason). */
export default function ReviewForm({ id, level, escalate, studentId, studentName, current, onStart }: {
  id: number; level: number; escalate: boolean; studentId: number; studentName: string;
  /** The level now in the student's file (null: never reviewed); undefined when it could not be loaded. */
  current?: number | null;
  /** Called when a decision is sent, so the card stays on the page after it leaves the server's queue. */
  onStart: () => void;
}) {
  const [state, action, pending] = useActionState<ReviewState, FormData>(reviewAssessment, {});
  const [lvl, setLvl] = useState(level);
  const [esc, setEsc] = useState(escalate);
  const [reason, setReason] = useState("");
  const [tried, setTried] = useState(false);
  const reasonField = useRef<HTMLInputElement>(null);
  const changed = lvl !== level || esc !== escalate;
  // The server's own rule (a reason only when something changes), checked here so the message is ours, in Hebrew.
  const reasonMissing = changed && !reason.trim();
  const showReasonError = tried && reasonMissing;
  const lowering = lowerWarning(current, lvl, lvl !== level);

  if (state.done) {
    const wasChanged = state.status ? state.status === "changed" : changed;
    const newEscalation = (state.escalate ?? esc) && !escalate;
    return (
      <div className="banner ok review-done" role="status">
        <p>
          <strong>{wasChanged ? "השינוי נשמר." : "ההערכה אושרה."}</strong>{" "}
          רמת הסיכון של {studentName} עודכנה ל&quot;{levelLabel(state.level ?? lvl)}&quot;.
        </p>
        {newEscalation && <p>נשלחה התראת הסלמה להנהלה.</p>}
        <p><Link href={`/students/${studentId}`} className="forward">לתיק התלמיד</Link></p>
      </div>
    );
  }

  // Dispatched here rather than by the form itself, so React does not reset the choices after a failed save.
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (reasonMissing) {
      setTried(true);
      reasonField.current?.focus();
      return;
    }
    onStart();
    const data = new FormData(e.currentTarget);
    startTransition(() => action(data));
  };

  return (
    <form action={action} onSubmit={onSubmit} noValidate className="decision-box" aria-labelledby={`decision-${id}`}>
      <h3 id={`decision-${id}`}>ההחלטה שלך</h3>
      <input type="hidden" name="id" value={id} />
      <div className="decision-fields">
        <label>רמה סופית
          <select id={`level-${id}`} name="final_level" value={lvl} onChange={(e) => setLvl(Number(e.target.value))}>
            {Object.keys(LEVELS).map((k) => <option key={k} value={k}>{levelOption(Number(k))}</option>)}
          </select>
        </label>
        <div className="check-field">
          <label>
            <input type="checkbox" id={`esc-${id}`} name="final_escalate" checked={esc} onChange={(e) => setEsc(e.target.checked)}
              aria-describedby={`esc-help-${id}`} />
            הסלמה להנהלה
          </label>
          <p className="field-help" id={`esc-help-${id}`}>נשלחת התראה לאנשי הצוות שמקבלים התראות.</p>
        </div>
      </div>
      {changed && (
        <div className="field">
          <label>סיבת השינוי (חובה)
            <input ref={reasonField} id={`reason-${id}`} name="reason" required value={reason} onChange={(e) => setReason(e.target.value)}
              placeholder="למשל: שוחחתי עם ההורים, המצב יציב" aria-invalid={showReasonError || undefined}
              aria-describedby={showReasonError ? `reason-error-${id}` : undefined} />
          </label>
          {showReasonError && <p className="field-error" id={`reason-error-${id}`}>יש לכתוב סיבה לשינוי.</p>}
        </div>
      )}
      <div className="live-slot" aria-live="polite">{lowering && <p className="banner warn">{lowering}</p>}</div>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      <div className="actions">
        <button type="submit" disabled={pending} aria-busy={pending || undefined}>
          {pending ? "שומרים…" : changed ? "שמירת שינוי" : "אישור ההערכה"}
        </button>
      </div>
    </form>
  );
}
