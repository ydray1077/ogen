import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { call } from "@/lib/records";
import { AddRoleForm, RoleRow, StaffRoleForm, type Role, type StaffRow } from "./Forms";

export const metadata: Metadata = { title: "תפקידים והרשאות" };

export default async function RolesAdmin() {
  const me = await currentUser();
  if (!me.permissions.includes("roles.manage")) {
    return (<><Nav me={me} /><main><Forbidden permission="roles.manage" /></main></>);
  }
  const [roles, staff] = await Promise.all([
    call<Role[]>("/roles", { staffId: me.staff_id }),
    call<StaffRow[]>("/staff", { staffId: me.staff_id }),
  ]);
  return (
    <>
      <Nav me={me} />
      <main>
        <h1>ניהול תפקידים</h1>
        <p className="muted">כל בית ספר מגדיר את צוות הניהול שלו. ההרשאות נבדקות בכל פעולה, ושינוי חל מיד.</p>
        <h2>תפקידים והרשאות</h2>
        {roles.map((r) => <RoleRow key={r.id} role={r} />)}
        <AddRoleForm />
        <h2>אנשי צוות</h2>
        <section className="card flush">
          <table><tbody>
            {staff.map((s) => (
              <tr key={s.id}>
                <td>{s.name}<div className="muted small" dir="ltr">{s.email}</div></td>
                <td><StaffRoleForm staff={s} roles={roles} /></td>
              </tr>
            ))}
          </tbody></table>
        </section>
      </main>
    </>
  );
}
