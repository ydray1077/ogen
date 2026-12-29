"use server";
import { revalidatePath } from "next/cache";
import { backgroundErrorText, backgroundProblem, savedMeanwhile } from "@/lib/background";
import { errorText } from "@/lib/labels";
import { call, callAgent, RecordsError, type Background, type StudentFile } from "@/lib/records";
import { roleErrorText, rolesFromForm } from "@/lib/roles";
import { requireStaff } from "@/lib/session";
import { stepErrorText } from "@/lib/steps";

export type BuildState = { error?: string };

export async function buildPlan(_: BuildState, form: FormData): Promise<BuildState> {
  const staffId = await requireStaff();
  const studentId = Number(form.get("student_id"));
  try {
    await callAgent("/plans", { method: "POST", staffId, body: JSON.stringify({ student_id: studentId }) });
  } catch (e) {
    const status = e instanceof RecordsError ? e.status : 500;
    if (status === 409) return { error: "אין עדיין תיעוד בתיק, ולכן אין על מה לבנות תוכנית. תעדו אירוע או שיחה ונסו שוב." };
    if (status === 502 || status === 503) return { error: "בניית תוכניות לא זמינה כרגע. נסו שוב בעוד כמה דקות. התוכנית הקיימת לא השתנתה." };
    return { error: errorText(status) };
  }
  revalidatePath(`/students/${studentId}`);
  return {};
}

export type StepState = { error?: string; ok?: number; text?: string; taken_on?: string; tries?: number };

/** Adds a treatment step (no step_id) or edits one. */
export async function saveStep(prev: StepState, form: FormData): Promise<StepState> {
  const staffId = await requireStaff();
  const studentId = Number(form.get("student_id"));
  const stepId = form.get("step_id");
  const text = String(form.get("text") ?? ""), takenOn = String(form.get("taken_on") ?? "");
  const body = JSON.stringify({ text, taken_on: takenOn });
  try {
    if (stepId) await call(`/steps/${Number(stepId)}`, { method: "PUT", staffId, body });
    else await call(`/incidents/${Number(form.get("incident_id"))}/students/${studentId}/steps`, { method: "POST", staffId, body });
  } catch (e) {
    // React resets the form after the action; send back what was typed so it is not lost.
    const err = e instanceof RecordsError ? stepErrorText(e.status, e.code) : stepErrorText(500, "");
    return { ...prev, error: err, text, taken_on: takenOn, tries: (prev.tries ?? 0) + 1 };
  }
  revalidatePath(`/students/${studentId}`);
  return { ok: (prev.ok ?? 0) + 1 };
}

export type RolesState = { error?: string; ok?: number };

/** Saves the roles of everyone on an incident: a new version with the same date, types and description. */
export async function saveRoles(prev: RolesState, form: FormData): Promise<RolesState> {
  const staffId = await requireStaff();
  const studentId = Number(form.get("student_id"));
  const incidentId = Number(form.get("incident_id"));
  try {
    const file = await call<StudentFile>(`/students/${studentId}/file`, { staffId });
    const inc = file.incidents.find((i) => i.id === incidentId);
    if (!inc) return { error: "האירוע כבר לא מופיע בתיק. רעננו את הדף." };
    const ids = (inc.participants ?? []).map((p) => p.student_id);
    const body = { kind: inc.kind, occurred_at: inc.occurred_at, types: inc.types, description: inc.description,
      student_ids: ids, roles: rolesFromForm(form, ids) };
    await call(`/incidents/${incidentId}`, { method: "PUT", staffId, body: JSON.stringify(body) });
  } catch (e) {
    if (!(e instanceof RecordsError)) return { error: errorText(500) };
    if (e.status === 403) return { error: "עריכת האירוע שמורה למי שתיעד אותו ולאנשי צוות עם הרשאת \"עריכת תיעוד של אחרים\"." };
    return { error: roleErrorText(e.code) ?? errorText(e.status) };
  }
  revalidatePath(`/students/${studentId}`);
  return { ok: (prev.ok ?? 0) + 1 };
}

export type BackgroundState = { error?: string; newer?: Background; ok?: Background };

/** Saves the personal background. When someone else saved first, returns their text and saves nothing. */
export async function saveBackground(studentId: number, text: string, version: number): Promise<BackgroundState> {
  const staffId = await requireStaff();
  const problem = backgroundProblem(text);
  if (problem) return { error: problem };
  let ok: Background;
  try {
    ok = await call<Background>(`/students/${Number(studentId)}/background`, { method: "PUT", staffId, body: JSON.stringify({ text, version }) });
  } catch (e) {
    if (!(e instanceof RecordsError)) return { error: errorText(500) };
    const newer = savedMeanwhile(e.code, e.details);
    if (newer) revalidatePath(`/students/${Number(studentId)}`);   // so leaving the form shows the saved text
    return newer ? { newer } : { error: backgroundErrorText(e.status) };
  }
  revalidatePath(`/students/${Number(studentId)}`);
  return { ok };
}
