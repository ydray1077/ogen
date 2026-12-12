"use client";
import { startTransition, useActionState, useRef, useState, type FormEvent } from "react";
import { closeAlert, type CloseState } from "./actions";

/** "סגירת הדגל…": opens, inside the card, the required note and the confirming button. The action and what it
 *  sends are unchanged; `onClosed` lets the card stay with its success message after it leaves the open list. */
export default function CloseForm({ id, onClosed }: { id: number; onClosed: () => void }) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const [tried, setTried] = useState(false);
  const field = useRef<HTMLTextAreaElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const [state, action, pending] = useActionState<CloseState, FormData>(async (prev, form) => {
    const out = await closeAlert(prev, form);
    if (out.done) onClosed();
    return out;
  }, {});
  const missing = !note.trim();
  const error = tried && missing ? "יש לכתוב מה נעשה בעקבות הדגל." : state.error;

  if (!open) {
    return (
      <div className="actions">
        <button type="button" ref={opener} className="secondary" aria-expanded={false}
          onClick={() => { setOpen(true); requestAnimationFrame(() => field.current?.focus()); }}>
          סגירת הדגל…
        </button>
      </div>
    );
  }

  // Dispatched here rather than by the form itself, so the note stays after a failed attempt.
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (missing) {
      setTried(true);
      field.current?.focus();
      return;
    }
    const data = new FormData(e.currentTarget);
    startTransition(() => action(data));
  };

  return (
    <form action={action} onSubmit={onSubmit} noValidate className="close-form">
      <input type="hidden" name="id" value={id} />
      <label>הערת סגירה: מה נעשה בעקבות הדגל (חובה)
        <textarea ref={field} id={`note-${id}`} name="note" rows={2} value={note} onChange={(e) => setNote(e.target.value)}
          placeholder="למשל: שיחה עם היועצת, עדכון ההורים" aria-invalid={error ? true : undefined}
          aria-describedby={`note-help-${id}${error ? ` note-error-${id}` : ""}`} />
      </label>
      <p className="field-help" id={`note-help-${id}`}>
        כתבו מה נעשה בעקבות הדגל. הדגל ייסגר אצל כל מי שקיבל אותו, וההערה תישמר עם השם שלך.
      </p>
      {error && <p className="field-error" id={`note-error-${id}`} role="alert">{error}</p>}
      <div className="actions">
        <button type="submit" disabled={pending} aria-busy={pending || undefined}>{pending ? "סוגרים…" : "סגירת הדגל"}</button>
        <button type="button" className="quiet" disabled={pending}
          onClick={() => { setOpen(false); setTried(false); requestAnimationFrame(() => opener.current?.focus()); }}>
          ביטול
        </button>
      </div>
    </form>
  );
}
