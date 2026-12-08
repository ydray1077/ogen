"use server";
import { call, RecordsError, type IncidentOut } from "@/lib/records";
import { errorText } from "@/lib/labels";
import { requireStaff } from "@/lib/session";

export type IncidentState = {
  ok?: IncidentOut;
  error?: string;
  fields?: Record<string, string>;
};

const FIELD_TEXT: Record<string, string> = {
  occurred_at: "התאריך לא תקין או בעתיד",
  description: "צריך לתאר את האירוע",
  student_ids: "צריך לבחור לפחות תלמיד אחד",
  type: "צריך לבחור סוג אירוע",
};

export async function createIncident(_: IncidentState, form: FormData): Promise<IncidentState> {
  const staffId = await requireStaff();
  const date = String(form.get("date") ?? "");
  const time = String(form.get("time") ?? "");
  const occurred = date && time ? new Date(`${date}T${time}:00`) : null;
  const body = {
    occurred_at: occurred && !isNaN(occurred.getTime()) ? occurred.toISOString() : "",
    type: String(form.get("type") ?? ""),
    student_ids: form.getAll("student_ids").map(Number),
    description: String(form.get("description") ?? ""),
  };
  try {
    const ok = await call<IncidentOut>("/incidents", { method: "POST", staffId, body: JSON.stringify(body) });
    return { ok };
  } catch (e) {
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
