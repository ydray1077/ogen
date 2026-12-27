"use client";
import Link from "next/link";
import { startTransition, useActionState, useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { INCIDENT_TYPES } from "@/lib/labels";
import type { Student } from "@/lib/records";
import MultiSelect from "@/components/MultiSelect";
import { hasUnsaved, missingParts, missingText, pickerResults, studentsWithoutRole, type Missing, type RecordKind } from "@/lib/record";
import { reveal } from "@/lib/reveal";
import { ROLES, ROLE_LABELS, mergeSuggestion, suggestionText } from "@/lib/roles";
import { jerusalemNow } from "@/lib/time";
import { createIncident, suggestRoles, type IncidentState } from "./actions";

const KIND_TEXT: Record<RecordKind, { name: string; help: string }> = {
  incident: { name: "אירוע חריג", help: "אלימות, הטרדה, איום, חשש לפגיעה עצמית" },
  session: { name: "שיחה עם תלמיד/ה", help: "כל שיחה: אישית, רגשית או מעקב. אם יופיע בה ביטוי מסוכן, היא תישמר כאירוע חריג." },
};
const SUGGESTED_TEXT = "המערכת הציעה תפקידים לפי התיאור. בדקו ושנו לפי הצורך.";

function PartTitle({ id, n, children }: { id: string; n: number; children: ReactNode }) {
  return <h2 className="part-title" id={id}><span className="part-num" aria-hidden="true">{n}</span>{children}</h2>;
}

export default function IncidentForm({ students, kinds, initialKind, initialStudentId = null, cancelHref, canReview }: {
  students: Student[];
  /** Whether the user may review assessments (sees the review queue): only then is the queue mentioned. */
  canReview: boolean;
  kinds: RecordKind[];
  initialKind: RecordKind;
  initialStudentId?: number | null;
  /** Where "ביטול" goes: the student's file when the form was opened from it, otherwise home. */
  cancelHref: string;
}) {
  const [kind, setKind] = useState<RecordKind>(initialKind);
  const [state, action, pending] = useActionState<IncidentState, FormData>(createIncident, {});
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<number[]>(initialStudentId === null ? [] : [initialStudentId]);
  // Nothing is listed until the user types; "הצגת כל התלמידים" opens the whole list in a scroll box.
  const [browse, setBrowse] = useState(false);
  const results = useMemo(() => pickerResults(students, query), [students, query]);
  const browsed = useMemo(
    () => students.filter((s) => s.name.includes(query.trim()) || s.class_name.includes(query.trim())),
    [students, query],
  );
  // Controlled fields, so what was typed stays after a failed save. The default "when" is now, in Israel time.
  const [when, setWhen] = useState(() => jerusalemNow());
  const [today] = useState(() => jerusalemNow().date);
  const [types, setTypes] = useState<string[]>([]);
  const [text, setText] = useState("");
  // Set when the user tried to save with required parts missing: from then on they are marked next to each field.
  const [checked, setChecked] = useState(false);
  const [roles, setRoles] = useState<Record<number, string>>({});
  const [touched, setTouched] = useState<Set<number>>(new Set());
  const [suggested, setSuggested] = useState<Set<number>>(new Set());
  const form = useRef<HTMLFormElement>(null);
  const description = useRef<HTMLTextAreaElement>(null);
  const doneTitle = useRef<HTMLHeadingElement>(null);
  // Read at reply time, not request time: a role the user picks while a suggestion is in flight must win,
  // and only the newest reply counts.
  const touchedNow = useRef<Set<number>>(new Set());
  const lastAsk = useRef(0);
  const ask = async (ids: number[]) => {
    if (kind !== "incident" || ids.length < 2) return;
    const n = ++lastAsk.current;
    const s = await suggestRoles(description.current?.value ?? "", ids);
    if (n !== lastAsk.current) return;
    const done = touchedNow.current;
    const fresh = Object.keys(s).map(Number).filter((id) => ids.includes(id) && !done.has(id));
    if (fresh.length === 0) return;
    setRoles((r) => mergeSuggestion(r, done, s));
    setSuggested((x) => new Set([...x, ...fresh]));
  };
  const toggle = (id: number) => {
    const next = picked.includes(id) ? picked.filter((x) => x !== id) : [...picked, id];
    setPicked(next);
    if (next.length > picked.length) void ask(next);
  };
  const choose = (id: number, role: string) => {
    setRoles((r) => ({ ...r, [id]: role }));
    touchedNow.current = new Set(touchedNow.current).add(id);
    setTouched(touchedNow.current);
  };
  const unchecked = kind === "incident" && picked.some((id) => suggested.has(id) && !touched.has(id));
  // The roles the system filled and nobody changed yet, for the line by the save button.
  const unconfirmed = picked.filter((id) => suggested.has(id) && !touched.has(id));

  const chosen = picked.map((id) => students.find((s) => s.id === id)).filter((s): s is Student => Boolean(s));
  const draft = {
    kind, date: when.date, time: when.time, students: chosen.map((s) => ({ id: s.id, name: s.name })), roles, types, description: text,
  };
  const missing = missingParts(draft);
  const suggestLine = suggestionText(chosen.filter((s) => unconfirmed.includes(s.id)).map((s) => ({ name: s.name, role: roles[s.id] })));
  // With one kind only (no choice to make), the "what" part is not shown and the parts are numbered from 1.
  const offset = kinds.length > 1 ? 1 : 0;
  const missingLine = missingText(draft);
  const flag = (m: Missing) => checked && missing.includes(m);
  const noRole = new Set(studentsWithoutRole(draft).map((s) => s.id));

  const whenError = flag("when") ? "יש למלא את השדה הזה." : state.fields?.occurred_at;
  const studentsError = flag("students") ? "יש לבחור לפחות תלמיד אחד." : state.fields?.student_ids;
  const typesError = flag("types") ? "יש לבחור לפחות סוג אירוע אחד." : state.fields?.types;
  const textError = flag("description") ? (kind === "session" ? "יש לכתוב סיכום של השיחה." : "יש לכתוב תיאור של האירוע.")
    : state.fields?.description;

  // Our own Hebrew checks instead of the browser's bubbles (which speak the browser's language).
  // The action is dispatched here rather than by the form itself: React resets a form after its own action
  // runs, which would clear the role selects after a failed save.
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (missing.length === 0) {
      const data = new FormData(e.currentTarget);
      startTransition(() => action(data));
      return;
    }
    setChecked(true);
    const first = missing[0];
    const selector = first === "when" ? (when.date ? "#time" : "#date")
      : first === "students" ? "#student-search"
      : first === "roles" ? `#role_${[...noRole][0]}`
      : first === "types" ? "#types-field button" : "#description";
    form.current?.querySelector<HTMLElement>(selector)?.focus();
  };

  useEffect(() => { if (state.ok) doneTitle.current?.focus(); }, [state.ok]);

  // Closing or reloading the tab with unsaved input asks the browser's own "leave the page?" first. Off once saved.
  const unsaved = !state.ok && hasUnsaved(draft, initialStudentId);
  useEffect(() => {
    if (!unsaved) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsaved]);

  if (state.ok) {
    const ok = state.ok;
    const where = ok.students.length === 1 ? `בתיק של ${ok.students[0].name}` : `בתיקים של ${ok.students.length} תלמידים`;
    const asIncident = kind === "session" && (ok.from_session === true || ok.kind === "incident");
    return (
      <section className="card record-done" aria-labelledby="done-title">
        <div className="banner ok" role="status">
          <h2 id="done-title" ref={doneTitle} tabIndex={-1} className="banner-title">
            {kind === "session" ? `השיחה נשמרה ${where}` : `האירוע נשמר ${where}`}
          </h2>
          {asIncident && <p>השיחה נשמרה כאירוע חריג, כי הופיע בה ביטוי מסוכן.</p>}
        </div>
        {ok.red_flag && <p className="banner bad" role="alert">נשלחה התראת דגל אדום לאנשי הצוות שמקבלים דגלים אדומים.</p>}
        <div className="done-files">
          <h3>התיקים שעודכנו</h3>
          <ul className="link-list">
            {ok.students.map((s) => <li key={s.id}><Link href={`/students/${s.id}`} className="forward">{s.name}</Link></li>)}
          </ul>
        </div>
        <p className="muted">
          {canReview
            ? "המערכת מעריכה עכשיו את רמת הסיכון של כל תלמיד (עד שתי דקות). ההערכה תופיע בתיק ובדף \"הערכות ואירועים\", ורמת הסיכון תתעדכן אחרי שתיבדק."
            : "המערכת מעריכה עכשיו את רמת הסיכון של כל תלמיד (עד שתי דקות). הערכת הסיכון תופיע בתיק התלמיד אחרי שאיש צוות מורשה יבדוק אותה."}
        </p>
        <div className="actions">
          {ok.students.length === 1 && <Link href={`/students/${ok.students[0].id}`} className="button">לתיק של {ok.students[0].name}</Link>}
          {/* A full load, as before: a fresh, empty form. */}
          <a href={kind === "session" ? "/incidents/new?kind=session" : "/incidents/new"} className="button secondary">תיעוד נוסף</a>
        </div>
      </section>
    );
  }

  const saveLabel = kind === "session" ? "שמירת השיחה" : "שמירת האירוע";
  return (
    <form ref={form} action={action} onSubmit={onSubmit} noValidate className="card record-form">
      <input type="hidden" name="kind" value={kind} />

      {kinds.length > 1 && (
        <section className="form-part" aria-labelledby="part-kind">
          <PartTitle id="part-kind" n={1}>מה מתעדים?</PartTitle>
          <div className="choice-cards" role="radiogroup" aria-labelledby="part-kind">
            {kinds.map((k) => (
              <label key={k} className="choice-card">
                <input type="radio" name="kind-choice" value={k} checked={kind === k} onChange={() => setKind(k)} />
                <span className="choice-text">
                  <span className="choice-title">{KIND_TEXT[k].name}</span>
                  <span className="choice-help">{KIND_TEXT[k].help}</span>
                </span>
              </label>
            ))}
          </div>
        </section>
      )}

      <section className="form-part" aria-labelledby="part-when">
        <PartTitle id="part-when" n={offset + 1}>מתי</PartTitle>
        <div className="field-pair">
          <label>תאריך
            <input id="date" name="date" type="date" value={when.date} max={today} required
              aria-invalid={whenError && !when.date ? true : undefined} aria-describedby={whenError ? "when-error" : undefined}
              onChange={(e) => setWhen((w) => ({ ...w, date: e.target.value }))} />
          </label>
          <label>שעה
            <input id="time" name="time" type="time" value={when.time} required
              aria-invalid={whenError && !when.time ? true : undefined} aria-describedby={whenError ? "when-error" : undefined}
              onChange={(e) => setWhen((w) => ({ ...w, time: e.target.value }))} />
          </label>
        </div>
        {whenError && <p className="field-error" id="when-error">{whenError}</p>}
      </section>

      <section className="form-part" aria-labelledby="part-who">
        <PartTitle id="part-who" n={offset + 2}>{kind === "session" ? "עם מי התקיימה השיחה" : "תלמידים מעורבים"}</PartTitle>
        {kind === "incident" && <p className="field-help">בחרו תפקיד לכל תלמיד. אחרי כתיבת התיאור המערכת מציעה תפקידים.</p>}
        <label>{chosen.length > 0 ? "הוספת תלמיד" : "חיפוש תלמיד"}
          <input id="student-search" type="search" placeholder="הקלידו שם או כיתה" value={query} autoComplete="off"
            aria-controls="student-picker" aria-invalid={studentsError ? true : undefined}
            aria-describedby={studentsError ? "students-error" : undefined} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <div id="student-picker" className="picker-area">
          {students.length === 0 ? <p className="picker-empty">אין תלמידים במערכת.</p> : browse ? (
            <div className="picker" role="group" aria-label="כל התלמידים">
              {browsed.length === 0 ? <p className="picker-empty">לא נמצאו תלמידים לחיפוש &quot;{query.trim()}&quot;.</p>
                : browsed.map((s) => (
                  <label key={s.id}>
                    <input type="checkbox" checked={picked.includes(s.id)} onChange={() => toggle(s.id)} />
                    {s.name} <span className="muted">({s.class_name})</span>
                  </label>
                ))}
            </div>
          ) : query.trim() && (
            <div className="picker-results" role="group" aria-label="תוצאות החיפוש">
              {results.total === 0 ? <p className="picker-empty">לא נמצאו תלמידים לחיפוש &quot;{query.trim()}&quot;.</p>
                : results.shown.map((s) => (
                  <label key={s.id}>
                    <input type="checkbox" checked={picked.includes(s.id)} onChange={() => toggle(s.id)} />
                    {s.name} <span className="muted">({s.class_name})</span>
                  </label>
                ))}
              {results.more > 0 && (
                <p className="picker-more">{results.more === 1 ? "נמצא עוד תלמיד אחד" : `נמצאו עוד ${results.more} תלמידים`}, דייקו את החיפוש.</p>
              )}
            </div>
          )}
          <p className="sr-only" role="status">
            {!browse && query.trim() ? (results.total === 0 ? "לא נמצאו תלמידים" : results.total === 1 ? "נמצא תלמיד אחד" : `נמצאו ${results.total} תלמידים`) : ""}
          </p>
        </div>
        {students.length > 0 && (
          <button type="button" className="quiet small picker-toggle" aria-expanded={browse} aria-controls="student-picker"
            onClick={() => setBrowse((b) => !b)}>
            {browse ? "הסתרת רשימת כל התלמידים" : "הצגת כל התלמידים"}
          </button>
        )}
        {chosen.length > 0 && (
          <ul className="picked-list" aria-label="תלמידים שנבחרו">
            {chosen.map((s) => {
              const roleError = checked && noRole.has(s.id);
              return (
                <li key={s.id} className="picked-row">
                  <input type="hidden" name="student_ids" value={s.id} />
                  <span className="picked-name">{s.name} <span className="muted">({s.class_name})</span></span>
                  {kind === "incident" && (
                    <label className="picked-role">
                      <span className="sr-only">התפקיד של {s.name} באירוע</span>
                      <select id={`role_${s.id}`} name={`role_${s.id}`} required value={roles[s.id] ?? ""}
                        aria-invalid={roleError || undefined} aria-describedby={roleError ? `role_${s.id}-error` : undefined}
                        onChange={(e) => choose(s.id, e.target.value)}>
                        <option value="" disabled>בחירת תפקיד</option>
                        {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
                      </select>
                    </label>
                  )}
                  {kind === "incident" && suggested.has(s.id) && !touched.has(s.id) && <span className="badge">הצעת המערכת</span>}
                  <button type="button" className="quiet small picked-remove" aria-label={`הסרה של ${s.name}`} onClick={() => toggle(s.id)}>
                    <span aria-hidden="true">✕</span> הסרה
                  </button>
                  {roleError && <p className="field-error picked-error" id={`role_${s.id}-error`}>יש לבחור תפקיד באירוע ל{s.name}.</p>}
                </li>
              );
            })}
          </ul>
        )}
        {unchecked && <p className="field-help suggest-note">{SUGGESTED_TEXT}</p>}
        {studentsError && <p className="field-error" id="students-error">{studentsError}</p>}
      </section>

      <section className="form-part" aria-labelledby="part-what">
        <PartTitle id="part-what" n={offset + 3}>{kind === "session" ? "על מה דיברתם" : "מה קרה"}</PartTitle>
        {kind === "incident" && (
          <div id="types-field">
            <MultiSelect name="types" label="סוגי האירוע" options={INCIDENT_TYPES} placeholder="בחירת סוגים"
              help="אפשר לבחור יותר מסוג אחד." defaultValue={types} onChange={setTypes} error={typesError} />
          </div>
        )}
        <label>{kind === "session" ? "סיכום השיחה" : "תיאור האירוע"}
          <textarea id="description" name="description" required ref={description} value={text}
            onChange={(e) => setText(e.target.value)} onBlur={() => void ask(picked)}
            aria-invalid={textError ? true : undefined} aria-describedby={textError ? "description-error" : undefined}
            placeholder={kind === "session" ? "על מה דיברתם, מה נאמר, מה ההמשך" : "מה קרה, מי היה מעורב, מה נאמר"} />
        </label>
        {textError && <p className="field-error" id="description-error">{textError}</p>}
      </section>

      {/* The suggestion fills the students part, above; this line (where the user is) says what it chose. */}
      {unchecked && (
        <div className="banner info" role="status">
          <p>{suggestLine}</p>
          <p>
            <button type="button" className="quiet small"
              onClick={() => reveal(form.current?.querySelector<HTMLElement>(`#role_${unconfirmed[0]}`) ?? null)}>
              לבדיקת התפקידים
            </button>
          </p>
        </div>
      )}
      <div className="form-actions">
        <button type="submit" disabled={pending} aria-busy={pending || undefined}
          aria-describedby={!pending && missingLine ? "save-note" : undefined}>
          {pending ? "שומרים…" : saveLabel}
        </button>
        <Link href={cancelHref} className="cancel-link">ביטול</Link>
        {!pending && missingLine && (
          <p id="save-note" className={checked ? "field-error" : "field-help"} role={checked ? "alert" : undefined}>{missingLine}</p>
        )}
      </div>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
    </form>
  );
}
