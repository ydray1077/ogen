"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, callAgent, RecordsError } from "@/lib/records";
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
    if (status === 409) return { error: "אין אירועים מתועדים לתלמיד" };
    if (status === 502 || status === 503) return { error: "שירות הבינה המלאכותית לא זמין כרגע, נסו שוב" };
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
