"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

/** After a successful review: done, with what the server saved ("confirmed" or "changed", the final level).
 *  conflict: the assessment was already reviewed or replaced (409), so this card can no longer be decided. */
export type ReviewState = { error?: string; conflict?: boolean; done?: boolean; status?: string; level?: number; escalate?: boolean };

export async function reviewAssessment(_: ReviewState, form: FormData): Promise<ReviewState> {
  const staffId = await requireStaff();
  const id = Number(form.get("id"));
  const body = {
    final_level: Number(form.get("final_level")),
    final_escalate: form.get("final_escalate") === "on",
    reason: String(form.get("reason") ?? "").trim() || null,
  };
  let saved: { status?: string; level?: number; escalate?: boolean } | null;
  try {
    saved = await call<{ status?: string; level?: number; escalate?: boolean }>(`/assessments/${id}/review`, { method: "POST", staffId, body: JSON.stringify(body) });
  } catch (e) {
    if (e instanceof RecordsError && e.status === 422) return { error: "כשמשנים את הרמה או ההסלמה יש לכתוב סיבה לשינוי." };
    if (e instanceof RecordsError && e.status === 409) return { error: "ההערכה כבר נבדקה או הוחלפה בהערכה חדשה. רעננו את הדף.", conflict: true };
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
  revalidatePath("/review");
  return { done: true, status: saved?.status, level: saved?.level ?? body.final_level, escalate: saved?.escalate ?? body.final_escalate };
}

export async function retryAssessment(form: FormData): Promise<void> {
  const staffId = await requireStaff();
  await call(`/assessments/${Number(form.get("id"))}/retry`, { method: "POST", staffId });
  revalidatePath("/review");
}
