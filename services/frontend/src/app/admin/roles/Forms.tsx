"use client";
import { startTransition, useActionState, useState, type FormEvent } from "react";
import { PERMISSION_GROUPS, PERMISSION_HELP, PERMISSIONS, permissionSummary, staffCountText } from "@/lib/labels";
import { addRole, deleteRole, savePermissions, setStaffRole, type AdminState } from "./actions";

export type Role = { id: number; name: string; permissions: string[]; staff_count: number };
export type StaffRow = { id: number; name: string; email: string; role_id: number; active: boolean };

const TOTAL = Object.keys(PERMISSIONS).length;

function Saved({ text }: { text: string }) {
  return <p className="banner ok" role="status">{text}</p>;
}

function Failed({ text }: { text: string }) {
  return <p className="banner bad" role="alert">{text}</p>;
}

/** One role: a closed `details` whose summary says who is in it, how many permissions it has and which ones it
 *  lacks (as saved), and, while collapsed, whether it has unsaved changes. Inside, the permissions in four groups,
 *  saving, and deleting (only an empty role, as before). */
export function RoleRow({ role }: { role: Role }) {
  const [state, action, pending] = useActionState<AdminState, FormData>(savePermissions, {});
  const [delState, delAction, deleting] = useActionState<AdminState, FormData>(deleteRole, {});
  const [checked, setChecked] = useState<Set<string>>(() => new Set(role.permissions));
  const [open, setOpen] = useState(false);
  // What is saved now. After a successful save the page reloads the roles, so this follows.
  const base = new Set(role.permissions);
  const dirty = checked.size !== base.size || [...checked].some((p) => !base.has(p));
  const count = role.permissions.filter((p) => p in PERMISSIONS).length;

  const toggle = (p: string, on: boolean) => setChecked((c) => {
    const next = new Set(c);
    if (on) next.add(p); else next.delete(p);
    return next;
  });

  // Dispatched here rather than by the form itself: React's form reset would put the boxes back as they were loaded.
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const removed = [...base].filter((p) => !checked.has(p) && p in PERMISSIONS);
    if (removed.length > 0 && role.staff_count > 0) {
      const who = role.staff_count === 1 ? "איש הצוות בתפקיד יאבד אותן מיד." : `${role.staff_count} אנשי הצוות בתפקיד יאבדו אותן מיד.`;
      if (!confirm(`להסיר מ"${role.name}" את ההרשאות: ${removed.map((p) => PERMISSIONS[p]).join(", ")}? ${who}`)) return;
    }
    const data = new FormData(e.currentTarget);
    startTransition(() => action(data));
  };

  return (
    <details className="card role-card" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="role-summary">
        <span className="role-name">{role.name}</span>
        <span className="role-meta">{staffCountText(role.staff_count)} · {count} מתוך {TOTAL} הרשאות</span>
        {dirty && !open && <span className="badge warn role-unsaved">שינויים שלא נשמרו</span>}
        <span className="role-open" aria-hidden="true">עריכת הרשאות</span>
        <span className="role-perms">{permissionSummary(role.permissions)}</span>
      </summary>
      <form action={action} onSubmit={onSubmit} className="role-form">
        <input type="hidden" name="role_id" value={role.id} />
        {PERMISSION_GROUPS.map((g) => (
          <fieldset key={g.title} className="perm-group">
            <legend>{g.title}</legend>
            <ul className="perm-list">
              {g.keys.map((k) => (
                <li key={k}>
                  <label className="perm-item">
                    <input type="checkbox" name="permissions" value={k} checked={checked.has(k)}
                      aria-describedby={`perm-${role.id}-${k}`} onChange={(e) => toggle(k, e.target.checked)} />
                    <span>{PERMISSIONS[k]}</span>
                  </label>
                  <p className="perm-help" id={`perm-${role.id}-${k}`}>{PERMISSION_HELP[k]}</p>
                </li>
              ))}
            </ul>
          </fieldset>
        ))}
        {/* Permissions the page does not know (none today) are kept as they are. */}
        {role.permissions.filter((p) => !(p in PERMISSIONS)).map((p) => <input key={p} type="hidden" name="permissions" value={p} />)}
        <div className="actions">
          <button type="submit" disabled={pending} aria-busy={pending || undefined}>{pending ? "שומרים…" : "שמירת ההרשאות"}</button>
          {dirty && !pending && <p className="field-help unsaved">יש בתפקיד הזה שינויים שלא נשמרו.</p>}
        </div>
        {state.error && <Failed text={state.error} />}
        {state.ok && !dirty && !pending && (
          <Saved text={`ההרשאות של "${role.name}" נשמרו. הן חלות מיד על כל אנשי הצוות בתפקיד.`} />
        )}
      </form>
      <div className="role-delete">
        {role.staff_count === 0 ? (
          <form action={delAction}
            onSubmit={(e) => { if (!confirm(`למחוק את התפקיד "${role.name}"? אין בו אנשי צוות. המחיקה סופית.`)) e.preventDefault(); }}>
            <input type="hidden" name="role_id" value={role.id} />
            <div className="actions">
              <button type="submit" className="danger" disabled={deleting} aria-busy={deleting || undefined}>
                {deleting ? "מוחקים…" : "מחיקת התפקיד"}
              </button>
            </div>
            {delState.error && <Failed text={delState.error} />}
          </form>
        ) : (
          <p className="card-sub">אפשר למחוק תפקיד רק כשאין בו אנשי צוות. העבירו אותם קודם לתפקיד אחר.</p>
        )}
      </div>
    </details>
  );
}

export function AddRoleForm() {
  const [state, action, pending] = useActionState<AdminState, FormData>(addRole, {});
  const [empty, setEmpty] = useState(false);
  return (
    <form action={action} noValidate className="card add-role" aria-labelledby="add-role-title"
      onSubmit={(e) => {
        const name = String(new FormData(e.currentTarget).get("name") ?? "").trim();
        setEmpty(!name);
        if (!name) e.preventDefault();
      }}>
      <h3 id="add-role-title">תפקיד חדש</h3>
      <label>שם התפקיד
        <input id="new-role" name="name" required placeholder="למשל: מחנכת שכבה" aria-invalid={empty || undefined}
          aria-describedby={empty ? "new-role-error" : undefined} />
      </label>
      {empty && <p className="field-error" id="new-role-error">יש למלא את השדה הזה.</p>}
      <div className="actions">
        <button type="submit" disabled={pending} aria-busy={pending || undefined}>{pending ? "מוסיפים…" : "הוספת התפקיד"}</button>
      </div>
      {state.error && <Failed text={state.error} />}
      {state.ok && !empty && <Saved text={`התפקיד "${state.name ?? ""}" נוסף. סמנו לו הרשאות ושמרו.`} />}
    </form>
  );
}

export function StaffRoleForm({ staff, roles }: { staff: StaffRow; roles: Role[] }) {
  const [state, action, pending] = useActionState<AdminState, FormData>(setStaffRole, {});
  const [roleId, setRoleId] = useState(staff.role_id);
  const newRole = roles.find((r) => r.id === state.roleId)?.name;
  // Dispatched here rather than by the form itself, so React's form reset does not put the old role back on screen.
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    startTransition(() => action(data));
  };
  return (
    <form action={action} onSubmit={onSubmit} className="staff-form">
      <input type="hidden" name="staff_id" value={staff.id} />
      <div className="staff-controls">
        <select id={`role-of-${staff.id}`} name="role_id" value={roleId} aria-label={`התפקיד של ${staff.name}`}
          onChange={(e) => setRoleId(Number(e.target.value))}>
          {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
        <button type="submit" className="secondary" disabled={pending} aria-busy={pending || undefined}>
          {pending ? "שומרים…" : "עדכון התפקיד"}
        </button>
      </div>
      {state.error && <Failed text={state.error} />}
      {state.ok && state.roleId === roleId && !pending && (
        <Saved text={`התפקיד של ${staff.name} עודכן ל"${newRole ?? ""}". ההרשאות החדשות חלות מיד.`} />
      )}
    </form>
  );
}
