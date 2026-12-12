import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { call, type Student } from "@/lib/records";
import IncidentForm from "./IncidentForm";

export const metadata: Metadata = { title: "תיעוד חדש" };

export default async function NewIncident({ searchParams }: { searchParams: Promise<{ student?: string | string[] }> }) {
  const me = await currentUser();
  const kinds = (["incident", "session"] as const).filter((k) => me.permissions.includes(`${k}.create`));
  if (kinds.length === 0) {
    return (<><Nav me={me} /><main><Forbidden /></main></>);
  }
  const students = await call<Student[]>("/students", { staffId: me.staff_id });
  // ?student=<id> preselects that student, but only if it is one this user may already pick.
  const { student } = await searchParams;
  const wanted = typeof student === "string" && /^\d+$/.test(student) ? Number(student) : null;
  const initialStudentId = students.some((s) => s.id === wanted) ? wanted : null;
  return (
    <>
      <Nav me={me} />
      <main>
        <h1>תיעוד</h1>
        <IncidentForm students={students} kinds={[...kinds]} initialStudentId={initialStudentId} />
      </main>
    </>
  );
}
