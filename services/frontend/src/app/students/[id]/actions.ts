"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, callAgent, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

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

export type EmotionState = { error?: string };

export async function setEmotion(_: EmotionState, form: FormData): Promise<EmotionState> {
  const staffId = await requireStaff();
  const studentId = Number(form.get("student_id"));
  try {
    await call(`/students/${studentId}/emotion`, {
      method: "POST", staffId,
      body: JSON.stringify({ state: String(form.get("state")), intensity: Number(form.get("intensity")) }),
    });
  } catch (e) {
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
  revalidatePath(`/students/${studentId}`);
  return {};
}
