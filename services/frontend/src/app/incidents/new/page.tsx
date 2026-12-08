import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { call, type Student } from "@/lib/records";
import IncidentForm from "./IncidentForm";

export default async function NewIncident() {
  const me = await currentUser();
  if (!me.permissions.includes("incident.create")) {
    return (<><Nav me={me} /><main><p className="banner bad">אין לך הרשאה לפעולה הזו</p></main></>);
  }
  const students = await call<Student[]>("/students", { staffId: me.staff_id });
  return (
    <>
      <Nav me={me} />
      <main>
        <h1>תיעוד אירוע</h1>
        <IncidentForm students={students} />
      </main>
    </>
  );
}
