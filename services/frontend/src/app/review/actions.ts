"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

export type ReviewState = { error?: string; done?: boolean };

export async function reviewAssessment(_: ReviewState, form: FormData): Promise<ReviewState> {
  const staffId = await requireStaff();
  const id = Number(form.get("id"));
  const body = {
    final_level: Number(form.get("final_level")),
    final_escalate: form.get("final_escalate") === "on",
    reason: String(form.get("reason") ?? "").trim() || null,
  };
  try {
    await call(`/assessments/${id}/review`, { method: "POST", staffId, body: JSON.stringify(body) });
  } catch (e) {
    if (e instanceof RecordsError && e.status === 422) return { error: "כשמשנים את הרמה או ההסלמה צריך לכתוב סיבה" };
    if (e instanceof RecordsError && e.status === 409) return { error: "ההערכה כבר נבדקה או הוחלפה בהערכה חדשה" };
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
  revalidatePath("/review");
  return { done: true };
}

export async function retryAssessment(form: FormData): Promise<void> {
  const staffId = await requireStaff();
  await call(`/assessments/${Number(form.get("id"))}/retry`, { method: "POST", staffId });
  revalidatePath("/review");
}
