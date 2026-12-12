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
        <header className="page-header">
          <div className="page-header-text">
            <h1>תפקידים והרשאות</h1>
            <p className="page-sub">
              כל בית ספר מגדיר את צוות הניהול שלו. ההרשאות נבדקות בכל פעולה, ושינוי חל מיד. כל איש צוות משויך לתפקיד
              אחד ומקבל את ההרשאות שלו.
            </p>
          </div>
        </header>
        <nav className="anchor-nav" aria-label="קטעים בדף">
          <a href="#roles">תפקידים</a>
          <a href="#staff">אנשי צוות</a>
        </nav>

        <section className="stack anchor-target" id="roles" aria-labelledby="roles-title">
          <div className="card-header">
            <h2 id="roles-title">תפקידים</h2>
            <p className="card-sub">פתחו תפקיד כדי לראות ולשנות את ההרשאות שלו.</p>
          </div>
          {roles.map((r) => <RoleRow key={r.id} role={r} />)}
          <AddRoleForm />
        </section>

        <section className="stack anchor-target" id="staff" aria-labelledby="staff-title">
          <h2 id="staff-title">אנשי צוות</h2>
          <div className="card flush">
            <table className="table-stack staff-table">
              <thead>
                <tr><th scope="col">שם</th><th scope="col">אימייל</th><th scope="col">תפקיד</th></tr>
              </thead>
              <tbody>
                {staff.map((s) => (
                  <tr key={s.id}>
                    <td className="staff-name">{s.name}</td>
                    <td className="staff-email" data-label="אימייל"><span dir="ltr">{s.email}</span></td>
                    <td className="staff-role"><StaffRoleForm staff={s} roles={roles} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </>
  );
}
