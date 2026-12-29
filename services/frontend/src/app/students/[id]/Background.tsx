"use client";
import { useEffect, useRef, useState, useTransition, type FormEvent } from "react";
import { BACKGROUND_MAX, backgroundProblem } from "@/lib/background";
import { fmtDate } from "@/lib/labels";
import type { Background } from "@/lib/records";
import { saveBackground } from "./actions";

const EXAMPLE = "למשל: ההורים נפרדו בקיץ, והקשר עם המשפחה טוב. אוהב כדורסל ונרגע כשיוצאים איתו לשיחה קצרה בחצר.";

function BackgroundForm({ studentId, background, onDone }:
  { studentId: number; background: Background | null; onDone: (saved?: Background) => void }) {
  const [base, setBase] = useState(background);            // the saved text this edit replaces
  const [text, setText] = useState(background?.text ?? "");
  const [error, setError] = useState<string>();
  const [conflict, setConflict] = useState(false);
  const [pending, start] = useTransition();
  const input = useRef<HTMLTextAreaElement>(null);
  const left = BACKGROUND_MAX - [...text.trim()].length;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (pending) return;
    const problem = backgroundProblem(text);
    setError(problem ?? undefined);
    if (problem) { input.current?.focus(); return; }
    start(async () => {
      try {
        const r = await saveBackground(studentId, text, base?.version ?? 0);
        if (r.ok) { onDone(r.ok); return; }
        if (r.newer) { setBase(r.newer); setConflict(true); }
        setError(r.error);
      } catch {
        setError("הרקע לא נשמר. בדקו את החיבור לאינטרנט ונסו שוב. מה שכתבתם עדיין כאן.");
      }
    });
  };
  const cancel = () => {
    if (text === (background?.text ?? "") || window.confirm("לצאת בלי לשמור? מה שכתבתם יימחק.")) onDone();
  };

  return (
    <form onSubmit={submit} className="background-form" noValidate>
      <label htmlFor="background-text">מה חשוב לדעת על התלמיד?</label>
      <textarea id="background-text" ref={input} rows={12} autoFocus value={text} placeholder={EXAMPLE}
        onChange={(e) => { setText(e.target.value); setError(undefined); }}
        aria-describedby={error ? "background-help background-error" : "background-help"} aria-invalid={error ? true : undefined} />
      {left <= 500 && <p className="field-help">{left >= 0 ? `נשארו ${left.toLocaleString("he-IL")} תווים` : `יותר מדי ב־${(-left).toLocaleString("he-IL")} תווים`}</p>}
      <div className="field-help" id="background-help">
        <p>מצב משפחתי, בריאות, חוזקות ומה עוזר לתלמיד. בלי שמות של בני משפחה.</p>
        <p>קרה משהו, או שיש סימן לסכנה? תעדו אירוע או שיחה. מה שנכתב כאן לא שולח התראה.</p>
      </div>
      {error && <p className="banner bad" id="background-error" role="alert">{error}</p>}
      {conflict && base && (
        <div className="banner warn" role="alert">
          <p><strong>{base.updated_by_name} עדכן/ה את הרקע בזמן שכתבתם, ולכן הטקסט שלכם עוד לא נשמר.</strong></p>
          <p>זה הנוסח השמור עכשיו. העתיקו ממנו מה שחסר לכם, ואז שמרו. השמירה תחליף אותו.</p>
          <p className="pre background-saved">{base.text || "(ריק)"}</p>
        </div>
      )}
      <div className="actions">
        <button type="submit" disabled={pending} aria-busy={pending || undefined}>
          {pending ? "שומרים…" : conflict ? "שמירת הנוסח שלי" : "שמירה"}
        </button>
        <button type="button" className="secondary" onClick={cancel} disabled={pending}>ביטול</button>
      </div>
    </form>
  );
}

/** "רקע אישי": what staff know about the student beyond the log. The next assessment and plan read it first. */
export default function BackgroundCard({ studentId, background: loaded, canEdit }:
  { studentId: number; background: Background | null; canEdit: boolean }) {
  const [editing, setEditing] = useState(false);
  // The page reloads a moment after a save. Until then show what was just saved, never the old text.
  const [mine, setMine] = useState<Background | null>(null);
  const background = mine && mine.version > (loaded?.version ?? 0) ? mine : loaded;
  const [closed, setClosed] = useState<"saved" | "cancelled" | null>(null);
  const section = useRef<HTMLElement>(null);
  const editButton = useRef<HTMLButtonElement>(null);
  // The form is much taller than the text: without this, closing it leaves the page scrolled past the card.
  useEffect(() => {
    if (editing || !closed) return;
    editButton.current?.focus({ preventScroll: true });
    section.current?.scrollIntoView({ block: "nearest" });
  }, [editing, closed]);
  const written = background?.text ? background : null;
  return (
    <section ref={section} className="card anchor-target" id="background" aria-labelledby="background-title">
      <div className="card-header">
        <h2 id="background-title">רקע אישי</h2>
        {canEdit && !editing && (
          <button ref={editButton} type="button" className="secondary" onClick={() => { setClosed(null); setEditing(true); }}>{written ? "עריכה" : "הוספת רקע"}</button>
        )}
        <p className="card-sub">המערכת קוראת את הרקע לפני ההערכה הבאה ולפני בניית תוכנית פעולה.</p>
      </div>
      {closed === "saved" && !editing && <p className="banner ok" role="status">הרקע נשמר.</p>}
      {editing ? <BackgroundForm studentId={studentId} background={background} onDone={(saved) => { if (saved) setMine(saved); setClosed(saved ? "saved" : "cancelled"); setEditing(false); }} />
        : written ? <p className="pre background-text">{written.text}</p>
          : <p className="muted">עדיין לא נכתב רקע על התלמיד.</p>}
      {background && !editing && (
        <p className="row-meta">עודכן לאחרונה: {background.updated_by_name}, {fmtDate(background.updated_at)}</p>
      )}
    </section>
  );
}
