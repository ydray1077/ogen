"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

export type RuleState = { error?: string };

export async function addRule(_: RuleState, form: FormData): Promise<RuleState> {
  const staffId = await requireStaff();
  const kind = String(form.get("kind"));
  const params =
    kind === "level" ? { min_level: Number(form.get("min_level")) }
    : kind === "count" ? { type: String(form.get("type")), n: Number(form.get("n")), days: Number(form.get("days") || 30) }
    : { type: String(form.get("type")) };
  try {
    await call("/alert-rules", { method: "POST", staffId, body: JSON.stringify({ kind, params }) });
  } catch (e) {
    if (e instanceof RecordsError && e.status === 422) return { error: "הערכים לא תקינים" };
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
  revalidatePath("/settings/alerts");
  return {};
}

export async function deleteRule(form: FormData): Promise<void> {
  const staffId = await requireStaff();
  await call(`/alert-rules/${Number(form.get("id"))}`, { method: "DELETE", staffId }).catch(() => undefined);
  revalidatePath("/settings/alerts");
}
