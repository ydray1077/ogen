"use client";
import { useActionState } from "react";
import { PERMISSIONS } from "@/lib/labels";
import { addRole, deleteRole, savePermissions, setStaffRole, type AdminState } from "./actions";

export type Role = { id: number; name: string; permissions: string[]; staff_count: number };
export type StaffRow = { id: number; name: string; email: string; role_id: number; active: boolean };

function Status({ s }: { s: AdminState }) {
  if (s.error) return <p className="err" role="alert">{s.error}</p>;
  if (s.ok) return <span className="muted">נשמר</span>;
  return null;
}

export function RoleRow({ role }: { role: Role }) {
  const [state, action, pending] = useActionState<AdminState, FormData>(savePermissions, {});
  const [delState, delAction] = useActionState<AdminState, FormData>(deleteRole, {});
  return (
    <article className="card" style={{ display: "grid", gap: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
        <strong>{role.name}</strong>
        <span className="muted">{role.staff_count} אנשי צוות</span>
      </div>
      <form action={action} style={{ display: "grid", gap: 8 }}>
        <input type="hidden" name="role_id" value={role.id} />
        <div className="perm-grid">
          {Object.entries(PERMISSIONS).map(([k, v]) => (
            <label key={k}>
              <input type="checkbox" name="permissions" value={k} defaultChecked={role.permissions.includes(k)} />
              {v}
            </label>
          ))}
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <button type="submit" disabled={pending}>שמירת הרשאות</button>
          <Status s={state} />
        </div>
      </form>
      {role.staff_count === 0 && (
        <form action={delAction}>
          <input type="hidden" name="role_id" value={role.id} />
          <button type="submit" className="secondary small">מחיקת התפקיד</button> <Status s={delState} />
        </form>
      )}
    </article>
  );
}

export function AddRoleForm() {
  const [state, action, pending] = useActionState<AdminState, FormData>(addRole, {});
  return (
    <form action={action} className="card" style={{ display: "flex", gap: 8, alignItems: "end", flexWrap: "wrap" }}>
      <label style={{ flex: 1, minWidth: 200 }}>תפקיד חדש<input id="new-role" name="name" required placeholder="למשל: מחנכת שכבה" /></label>
      <button type="submit" disabled={pending}>הוספה</button>
      <Status s={state} />
    </form>
  );
}

export function StaffRoleForm({ staff, roles }: { staff: StaffRow; roles: Role[] }) {
  const [state, action, pending] = useActionState<AdminState, FormData>(setStaffRole, {});
  return (
    <form action={action} style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      <input type="hidden" name="staff_id" value={staff.id} />
      <select id={`role-of-${staff.id}`} name="role_id" defaultValue={staff.role_id} aria-label={`התפקיד של ${staff.name}`}>
        {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
      </select>
      <button type="submit" className="secondary small" disabled={pending}>עדכון</button>
      <Status s={state} />
    </form>
  );
}
