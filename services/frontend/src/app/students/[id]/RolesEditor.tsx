"use client";
import { useActionState } from "react";
import type { Participant } from "@/lib/records";
import { ROLES, ROLE_LABELS } from "@/lib/roles";
import { saveRoles, type RolesState } from "./actions";

/** Every student on the incident with a required role; old incidents (no roles yet) open empty. */
export default function RolesEditor({ studentId, incidentId, participants }:
  { studentId: number; incidentId: number; participants: Participant[] }) {
  const [state, action, pending] = useActionState<RolesState, FormData>(saveRoles, {});
  return (
    <details className="roles-editor">
      <summary>עריכת התפקידים באירוע</summary>
      <form action={action} className="roles-form">
        <input type="hidden" name="student_id" value={studentId} />
        <input type="hidden" name="incident_id" value={incidentId} />
        {participants.map((p) => (
          <label key={`${p.student_id}-${state.ok ?? 0}`} className="role-row">
            <span>{p.name}</span>
            <select name={`role_${p.student_id}`} required defaultValue={p.role ?? ""}
              onInvalid={(e) => e.currentTarget.setCustomValidity("יש לבחור תפקיד לכל תלמיד")}
              onChange={(e) => e.currentTarget.setCustomValidity("")}>
              <option value="" disabled>בחירת תפקיד</option>
              {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
            </select>
          </label>
        ))}
        {state.error && <p className="banner bad" role="alert">{state.error}</p>}
        {state.ok && !state.error && (
          <p className="banner ok" role="status">התפקידים נשמרו. הערכת הסיכון של התלמידים באירוע תתעדכן בדקות הקרובות.</p>
        )}
        <div className="actions">
          <button type="submit" className="small" disabled={pending} aria-busy={pending || undefined}>{pending ? "שומרים…" : "שמירת התפקידים"}</button>
        </div>
      </form>
    </details>
  );
}
