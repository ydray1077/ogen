"use server";
import { call, callAgent, RecordsError, type IncidentOut, type Student } from "@/lib/records";
import { roleErrorText, rolesFromForm } from "@/lib/roles";
import { errorText } from "@/lib/labels";
import { requireStaff } from "@/lib/session";
import { jerusalemToIso } from "@/lib/time";

export type IncidentState = {
  ok?: IncidentOut;
  error?: string;
  fields?: Record<string, string>;
};

const FIELD_TEXT: Record<string, string> = {
  occurred_at: "התאריך לא תקין או בעתיד",
  description: "צריך לתאר את האירוע",
  student_ids: "צריך לבחור לפחות תלמיד אחד",
  types: "צריך לבחור לפחות סוג אירוע אחד",
};

export async function createIncident(_: IncidentState, form: FormData): Promise<IncidentState> {
  const staffId = await requireStaff();
  const date = String(form.get("date") ?? "");
  const time = String(form.get("time") ?? "");
  const kind = String(form.get("kind") ?? "incident");
  const body = {
    kind,
    // The form's date and time are Israel wall-clock time, whatever the server's time zone is.
    occurred_at: jerusalemToIso(date, time) ?? "",
    types: kind === "incident" ? form.getAll("types").map(String) : [],
    student_ids: form.getAll("student_ids").map(Number),
    description: String(form.get("description") ?? ""),
    roles: {} as Record<number, string>,
  };
  if (kind === "incident") body.roles = rolesFromForm(form, body.student_ids);
  try {
    const ok = await call<IncidentOut>("/incidents", { method: "POST", staffId, body: JSON.stringify(body) });
    return { ok };
  } catch (e) {
    const roleText = e instanceof RecordsError ? roleErrorText(e.code) : undefined;
    if (roleText) return { error: roleText };
    if (e instanceof RecordsError && e.status === 422) {
      const fields: Record<string, string> = {};
      for (const f of (e.details.fields as { loc: string[] }[]) ?? []) {
        const name = f.loc[1];
        if (name && FIELD_TEXT[name]) fields[name] = FIELD_TEXT[name];
      }
      return { fields, error: Object.keys(fields).length ? undefined : "חלק מהשדות לא תקינים" };
    }
    if (e instanceof RecordsError && e.code === "STUDENT_NOT_FOUND") return { error: "אחד התלמידים לא נמצא" };
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
}

/** The agent's guess at each student's role, from the description. Optional help: {} on any failure. */
export async function suggestRoles(description: string, ids: number[]): Promise<Record<string, string>> {
  const staffId = await requireStaff();
  if (ids.length < 2 || description.trim().length < 10) return {};
  try {
    const all = await call<Student[]>("/students", { staffId });
    const students = all.filter((s) => ids.includes(s.id)).map((s) => ({ id: s.id, name: s.name, gender: s.gender }));
    const r = await callAgent<{ roles: Record<string, string> }>("/roles/suggest", {
      method: "POST", staffId, body: JSON.stringify({ description, students }),
    });
    return r.roles ?? {};
  } catch {
    return {};
  }
}
