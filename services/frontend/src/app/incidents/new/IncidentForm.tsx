"use client";
import Link from "next/link";
import { useActionState, useMemo, useRef, useState } from "react";
import { INCIDENT_TYPES } from "@/lib/labels";
import type { Student } from "@/lib/records";
import MultiSelect from "@/components/MultiSelect";
import { ROLES, ROLE_LABELS, mergeSuggestion } from "@/lib/roles";
import { createIncident, suggestRoles, type IncidentState } from "./actions";

type Kind = "incident" | "session";

export default function IncidentForm({ students, kinds, initialStudentId = null }: {
  students: Student[];
  kinds: Kind[];
  initialStudentId?: number | null;
}) {
  const [kind, setKind] = useState<Kind>(kinds[0]);
  const [state, action, pending] = useActionState<IncidentState, FormData>(createIncident, {});
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<number[]>(initialStudentId === null ? [] : [initialStudentId]);
  const shown = useMemo(
    () => students.filter((s) => s.name.includes(query.trim()) || s.class_name.includes(query.trim())),
    [students, query],
  );
  const now = new Date();
  const today = now.toLocaleDateString("en-CA");
  const hhmm = now.toTimeString().slice(0, 5);
  const [roles, setRoles] = useState<Record<number, string>>({});
  const [touched, setTouched] = useState<Set<number>>(new Set());
  const [suggested, setSuggested] = useState<Set<number>>(new Set());
  const description = useRef<HTMLTextAreaElement>(null);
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
  const unchecked = picked.some((id) => suggested.has(id) && !touched.has(id));

  if (state.ok) {
    return (
      <div className="card">
        <p className="banner ok">{kind === "session" ? "השיחה נשמרה" : "האירוע נשמר"}</p>
        {state.ok.red_flag && <p className="banner bad">נשלחה התראת דגל אדום</p>}
        <p>התיקים שעודכנו:</p>
        <ul>{state.ok.students.map((s) => <li key={s.id}><Link href={`/students/${s.id}`}>{s.name}</Link></li>)}</ul>
        <p className="muted">הערכת הסיכון תתווסף בהמשך.</p>
        <a href="/incidents/new">תיעוד נוסף</a>
      </div>
    );
  }

  return (
    <form action={action} className="card">
      <input type="hidden" name="kind" value={kind} />
      {kinds.length > 1 && (
        <fieldset className="kind-toggle">
          <legend>מה מתעדים?</legend>
          {kinds.map((k) => (
            <label key={k}>
              <input type="radio" name="kind-choice" value={k} checked={kind === k} onChange={() => setKind(k)} />
              {k === "incident" ? "אירוע חריג" : "שיחה שגרתית"}
            </label>
          ))}
        </fieldset>
      )}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        <label>תאריך<input id="date" name="date" type="date" defaultValue={today} max={today} required /></label>
        <label>שעה<input id="time" name="time" type="time" defaultValue={hhmm} required /></label>
        {kind === "incident" && (
          <MultiSelect name="types" label="סוגי האירוע" options={INCIDENT_TYPES} placeholder="אפשר לבחור כמה סוגים" />
        )}
      </div>
      {state.fields?.occurred_at && <p className="err">{state.fields.occurred_at}</p>}
      {state.fields?.types && <p className="err">{state.fields.types}</p>}
      <fieldset style={{ border: 0, padding: 0, margin: 0, display: "grid", gap: 6 }}>
        <legend style={{ fontWeight: 500 }}>{kind === "session" ? "עם מי התקיימה השיחה" : "תלמידים מעורבים"}</legend>
        {picked.length > 0 && (
          <div className="chips">
            {picked.map((id) => {
              const s = students.find((x) => x.id === id)!;
              return <button type="button" className="chip-remove" key={id} onClick={() => toggle(id)}>{s.name} ✕</button>;
            })}
          </div>
        )}
        <input id="student-search" type="search" placeholder="חיפוש לפי שם או כיתה" value={query}
          onChange={(e) => setQuery(e.target.value)} />
        <div className="picker">
          {shown.map((s) => (
            <label key={s.id}>
              <input type="checkbox" name="student_ids" value={s.id} checked={picked.includes(s.id)} onChange={() => toggle(s.id)} />
              {s.name} <span className="muted">({s.class_name})</span>
            </label>
          ))}
        </div>
        {picked.filter((id) => !shown.some((s) => s.id === id)).map((id) => (
          <input key={id} type="hidden" name="student_ids" value={id} />
        ))}
        {state.fields?.student_ids && <p className="err">{state.fields.student_ids}</p>}
      </fieldset>
      {kind === "incident" && picked.length > 0 && (
        <fieldset style={{ border: 0, padding: 0, margin: 0, display: "grid", gap: 6 }}>
          <legend style={{ fontWeight: 500 }}>תפקיד כל תלמיד באירוע</legend>
          {picked.map((id) => {
            const s = students.find((x) => x.id === id)!;
            return (
              <label key={id} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <span>{s.name}</span>
                <select name={`role_${id}`} required value={roles[id] ?? ""}
                  onInvalid={(e) => e.currentTarget.setCustomValidity("יש לבחור תפקיד לכל תלמיד")}
                  onChange={(e) => { e.currentTarget.setCustomValidity(""); choose(id, e.target.value); }}>
                  <option value="" disabled>בחירת תפקיד</option>
                  {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
                </select>
              </label>
            );
          })}
          {unchecked && <p className="muted">התפקידים הוצעו אוטומטית — כדאי לבדוק</p>}
        </fieldset>
      )}
      <label>{kind === "session" ? "סיכום השיחה" : "תיאור האירוע"}
        <textarea id="description" name="description" required ref={description} onBlur={() => void ask(picked)}
          placeholder={kind === "session" ? "על מה דיברתם, מה נאמר, מה ההמשך" : "מה קרה, מי היה מעורב, מה נאמר"} />
      </label>
      {state.fields?.description && <p className="err">{state.fields.description}</p>}
      {state.error && <p className="err" role="alert">{state.error}</p>}
      <button type="submit" disabled={pending || picked.length === 0}>{pending ? "שומר…" : kind === "session" ? "שמירת השיחה" : "שמירת האירוע"}</button>
    </form>
  );
}
