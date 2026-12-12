import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { ASSESSMENT_STATUS, DIMENSIONS, fmtDate, GENDERS, INCIDENT_TYPES, levelLabel } from "@/lib/labels";
import { call, RecordsError, type Plan, type StudentFile } from "@/lib/records";
import PlanSection from "./PlanSection";
import StepsCell from "./StepsCell";
import RolesEditor from "./RolesEditor";
import { roleLabel } from "@/lib/roles";

export const metadata: Metadata = { title: "תיק תלמיד" };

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
        <h1>{student.name} <span className="muted">· {student.class_name} · מין: {GENDERS[student.gender] ?? student.gender}</span></h1>
        <p>רמת סיכון: <strong>{levelLabel(student.level)}</strong>
          {student.level_since && <span className="muted"> · מאז {fmtDate(student.level_since)}</span>}</p>
        {file.assessments.length > 0 && (() => {
          const a = file.assessments[0];
          return (
            <section className="card" style={{ display: "grid", gap: 6 }}>
              <h2 style={{ margin: 0 }}>הערכה אחרונה</h2>
              <p style={{ margin: 0 }}>{ASSESSMENT_STATUS[a.status] ?? a.status}
                {a.level !== null && <> · הצעת המערכת: {levelLabel(a.level)}</>}
                {a.final_level !== null && <> · סופי: <strong>{levelLabel(a.final_level)}</strong></>}
                {a.escalate && <> · <span className="flag">הוסלם</span></>}</p>
              {a.review_reason && <p className="muted" style={{ margin: 0 }}>סיבת השינוי: {a.review_reason}</p>}
              {a.why && a.why.length > 0 && (
                <ul style={{ margin: 0 }}>
                  {a.why.map((w, i) => <li key={i}><strong>{DIMENSIONS[w.dimension] ?? w.dimension}:</strong> {w.text}</li>)}
                </ul>
              )}
            </section>
          );
        })()}
        <PlanSection studentId={student.id} plan={plan} canBuild={me.permissions.includes("plan.create")} />
        <section className="card">
          <h2 style={{ marginTop: 0 }}>אירועים ושיחות</h2>
          {incidents.length === 0 ? <p className="muted">אין רשומות בתיק.</p> : (
            <table className="table-stack">
              <thead><tr><th>מתי</th><th>סוג</th><th>תיאור</th><th>צעדים שננקטו</th></tr></thead>
              <tbody>
                {incidents.map((i) => (
                  <tr key={`${i.id}-${i.version}`}>
                    <td data-label="מתי">{fmtDate(i.occurred_at)}</td>
                    <td data-label="סוג">
                      <span className={i.kind === "session" ? "chip" : "chip incident"}>{i.kind === "session" ? "שיחה" : i.from_session ? "שיחה שהפכה לאירוע" : "אירוע חריג"}</span>
                      {i.kind !== "session" && <div>{i.types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</div>}
                      {i.kind !== "session" && <div className="muted">תפקיד: {roleLabel(i.my_role)}</div>}
                      {i.red_flag && <div className="flag">דגל אדום</div>}</td>
                    <td data-label="תיאור">
                      <div style={{ whiteSpace: "pre-wrap" }}>{i.description}</div>
                      {i.kind !== "session" && (i.participants?.length ?? 0) > 0
                        && (me.permissions.includes("incident.create") || me.permissions.includes("incident.edit")) && (
                        <RolesEditor studentId={student.id} incidentId={i.id} participants={i.participants ?? []} />
                      )}
                    </td>
                    <td data-label="צעדים שננקטו"><StepsCell studentId={student.id} incidentId={i.id} steps={i.steps ?? []} myId={me.staff_id}
                      canAdd={me.permissions.includes("steps.record")} canEditAll={me.permissions.includes("incident.edit")} /></td>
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
