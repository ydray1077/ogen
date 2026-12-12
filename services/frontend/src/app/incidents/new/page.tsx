import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { call, type Student } from "@/lib/records";
import IncidentForm from "./IncidentForm";

export const metadata: Metadata = { title: "תיעוד חדש" };

type Params = { student?: string | string[]; kind?: string | string[] };

export default async function NewIncident({ searchParams }: { searchParams: Promise<Params> }) {
  const me = await currentUser();
  const kinds = (["incident", "session"] as const).filter((k) => me.permissions.includes(`${k}.create`));
  if (kinds.length === 0) {
    return (<><Nav me={me} /><main><Forbidden /></main></>);
  }
  const students = await call<Student[]>("/students", { staffId: me.staff_id });
  // ?student=<id> preselects that student, but only if it is one this user may already pick.
  const { student, kind } = await searchParams;
  const wanted = typeof student === "string" && /^\d+$/.test(student) ? Number(student) : null;
  const initialStudentId = students.some((s) => s.id === wanted) ? wanted : null;
  // ?kind=session|incident picks the starting kind, but only one this user may record.
  const initialKind = kinds.find((k) => k === kind) ?? kinds[0];
  const both = kinds.length > 1;
  const title = both ? "תיעוד חדש" : kinds[0] === "incident" ? "תיעוד אירוע" : "תיעוד שיחה";
  const sub = both ? "אירוע חריג או שיחה עם תלמיד/ה. התיעוד נשמר בתיק של כל תלמיד שנבחר."
    : kinds[0] === "incident" ? "אירוע חריג: אלימות, הטרדה, איום או חשש לפגיעה עצמית. התיעוד נשמר בתיק של כל תלמיד שנבחר."
    : "שיחה עם תלמיד/ה. התיעוד נשמר בתיק של כל תלמיד שנבחר.";
  return (
    <>
      <Nav me={me} />
      <main>
        <header className="page-header">
          <div className="page-header-text">
            <h1>{title}</h1>
            <p className="page-sub">{sub}</p>
          </div>
        </header>
        <IncidentForm students={students} kinds={[...kinds]} initialKind={initialKind} initialStudentId={initialStudentId}
          cancelHref={initialStudentId === null ? "/" : `/students/${initialStudentId}`}
          canReview={me.permissions.includes("assessment.review")} />
      </main>
    </>
  );
}
