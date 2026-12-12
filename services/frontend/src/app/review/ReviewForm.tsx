"use client";
import { startTransition, useActionState, useEffect, useRef, useState, type FormEvent } from "react";
import { LEVELS, levelOption } from "@/lib/labels";
import { lowerWarning, reviewOutcome, type Outcome } from "@/lib/review";
import { reveal } from "@/lib/reveal";
import { reviewAssessment, type ReviewState } from "./actions";

/** "ההחלטה שלך": confirm the system's suggestion, or change the level or the escalation (with a reason).
 *  After a save (or an "already reviewed" reply) the card shows the outcome at its top instead of this box. */
export default function ReviewForm({ id, level, escalate, current, onStart, onOutcome }: {
  id: number; level: number; escalate: boolean;
  /** The level now in the student's file (null: never reviewed); undefined when it could not be loaded. */
  current?: number | null;
  /** Called when a decision is sent, so the card stays on the page after it leaves the server's queue. */
  onStart: () => void;
  /** Called with the saved decision, or the 409 message, which then replace this box. */
  onOutcome: (o: Outcome) => void;
}) {
  const [lvl, setLvl] = useState(level);
  const [esc, setEsc] = useState(escalate);
  const [reason, setReason] = useState("");
  const [tried, setTried] = useState(false);
  const reasonField = useRef<HTMLInputElement>(null);
  const errorBox = useRef<HTMLParagraphElement>(null);
  const [state, action, pending] = useActionState<ReviewState, FormData>(async (prev, data) => {
    const next = await reviewAssessment(prev, data);
    const sent = { level: Number(data.get("final_level")), escalate: data.get("final_escalate") === "on" };
    const outcome = reviewOutcome(next, sent, { level, escalate });
    if (outcome) onOutcome(outcome);
    return next;
  }, {});
  const changed = lvl !== level || esc !== escalate;
  // The server's own rule (a reason only when something changes), checked here so the message is ours, in Hebrew.
  const reasonMissing = changed && !reason.trim();
  const showReasonError = tried && reasonMissing;
  const lowering = lowerWarning(current, lvl, lvl !== level);

  // Any other error stays here, next to the button; it is brought into view all the same.
  useEffect(() => { if (state.error && !state.conflict) reveal(errorBox.current); }, [state]);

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
      {state.error && !state.conflict && (
        <p className="banner bad reveal-target" role="alert" ref={errorBox} tabIndex={-1}>{state.error}</p>
      )}
      <div className="actions">
        <button type="submit" disabled={pending} aria-busy={pending || undefined}>
          {pending ? "שומרים…" : changed ? "שמירת שינוי" : "אישור ההערכה"}
        </button>
      </div>
    </form>
  );
}
