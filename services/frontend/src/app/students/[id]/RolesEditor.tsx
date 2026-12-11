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
    <details>
      <summary className="muted">עריכת תפקידים</summary>
      <form action={action} style={{ display: "grid", gap: 6, marginTop: 6 }}>
        <input type="hidden" name="student_id" value={studentId} />
        <input type="hidden" name="incident_id" value={incidentId} />
        {participants.map((p) => (
          <label key={`${p.student_id}-${state.ok ?? 0}`} style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <span>{p.name}</span>
            <select name={`role_${p.student_id}`} required defaultValue={p.role ?? ""}
              onInvalid={(e) => e.currentTarget.setCustomValidity("יש לבחור תפקיד לכל תלמיד")}
              onChange={(e) => e.currentTarget.setCustomValidity("")}>
              <option value="" disabled>בחירת תפקיד</option>
              {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
            </select>
          </label>
        ))}
        {state.error && <p className="banner bad" role="alert" style={{ margin: 0 }}>{state.error}</p>}
        {state.ok && !state.error && <p className="banner ok" style={{ margin: 0 }}>התפקידים נשמרו</p>}
        <button type="submit" className="small" disabled={pending}>{pending ? "שומר…" : "שמירת התפקידים"}</button>
      </form>
    </details>
  );
}
