import { notFound } from "next/navigation";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { fmtDate, INCIDENT_TYPES, levelLabel } from "@/lib/labels";
import { call, RecordsError, type Plan, type StudentFile } from "@/lib/records";
import PlanSection from "./PlanSection";

export default async function StudentPage({ params }: { params: Promise<{ id: string }> }) {
  const me = await currentUser();
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let file: StudentFile;
  try {
    file = await call<StudentFile>(`/students/${id}/file`, { staffId: me.staff_id });
  } catch (e) {
    if (e instanceof RecordsError && e.status === 404) notFound();
    throw e;
  }
  const { student, incidents } = file;
  let plan: Plan | null = null;
  try {
    plan = await call<Plan>(`/students/${id}/plans/latest`, { staffId: me.staff_id });
  } catch (e) {
    if (!(e instanceof RecordsError && e.status === 404)) throw e;
  }
  return (
    <>
      <Nav me={me} />
      <main>
        <h1>{student.name} <span className="muted">· {student.class_name}</span></h1>
        <p>רמת סיכון: <strong>{levelLabel(student.level)}</strong></p>
        <PlanSection studentId={student.id} plan={plan} canBuild={me.permissions.includes("plan.create")} />
        <section className="card">
          <h2 style={{ marginTop: 0 }}>אירועים ושיחות</h2>
          {incidents.length === 0 ? <p className="muted">אין רשומות בתיק.</p> : (
            <table>
              <thead><tr><th>מתי</th><th>סוג</th><th>תיאור</th></tr></thead>
              <tbody>
                {incidents.map((i) => (
                  <tr key={`${i.id}-${i.version}`}>
                    <td>{fmtDate(i.occurred_at)}</td>
                    <td>
                      <span className={i.kind === "session" ? "chip" : "chip incident"}>{i.kind === "session" ? "שיחה" : "אירוע חריג"}</span>
                      {i.kind !== "session" && <div>{i.types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</div>}
                      {i.red_flag && <div className="flag">דגל אדום</div>}</td>
                    <td style={{ whiteSpace: "pre-wrap" }}>{i.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </main>
    </>
  );
}
