"use client";
import { useActionState } from "react";
import { changeMember, type MemberState } from "./actions";

export type Member = { id: number; name: string; role: string; added_by: string | null };

/** The owner's list of who sees the alerts area: the owners (fixed), the members with "הסרה", and a picker to add. */
export default function MembersForm({ owners, members, staff }: { owners: Member[]; members: Member[]; staff: Member[] }) {
  const [state, act, pending] = useActionState<MemberState, FormData>(changeMember, {});
  return (
    <section className="card" aria-labelledby="members-title">
      <div className="card-header">
        <h2 id="members-title">מי רואה את ההתראות ({owners.length + members.length})</h2>
      </div>
      <p className="card-sub">מי שבאזור מקבל הסלמות להנהלה, דגלים אדומים וכללי התראה אישיים. היועצת מקבלת דגלים אדומים גם בלי להיות כאן, בראש הדף &quot;הערכות ואירועים&quot;.</p>
      <div className="live-slot" role="status">{state.done && <p className="banner ok">{state.done}</p>}</div>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      <ul className="row-list">
        {owners.map((m) => (
          <li key={m.id} className="row rule-row">
            <span className="rule-text">{m.name} · {m.role}</span>
            <span className="badge">בעלת האזור</span>
          </li>
        ))}
        {members.map((m) => (
          <li key={m.id} className="row rule-row">
            <span className="rule-text">{m.name} · {m.role}{m.added_by && <span className="row-meta"> · צורף ע״י {m.added_by}</span>}</span>
            <form action={act} className="rule-delete"
              onSubmit={(e) => {
                if (!confirm(`להסיר את ${m.name} מאזור ההתראות? ההסלמות הפתוחות שלו ייסגרו אצלו.`)) e.preventDefault();
              }}>
              <input type="hidden" name="staff_id" value={m.id} />
              <input type="hidden" name="op" value="remove" />
              <button type="submit" className="danger small" disabled={pending} aria-label={`הסרת ${m.name} מאזור ההתראות`}>הסרה</button>
            </form>
          </li>
        ))}
      </ul>
      {staff.length > 0 && (
        <form action={act} className="add-member">
          <label htmlFor="add-staff">הוספת איש צוות</label>
          <select id="add-staff" name="staff_id" defaultValue="" required>
            <option value="" disabled>בחרו איש צוות</option>
            {staff.map((m) => <option key={m.id} value={m.id}>{m.name} · {m.role}</option>)}
          </select>
          <input type="hidden" name="op" value="add" />
          <button type="submit" disabled={pending} aria-busy={pending || undefined}>{pending ? "מוסיפים…" : "הוספה לאזור"}</button>
        </form>
      )}
    </section>
  );
}
