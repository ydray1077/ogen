"use server";
import { revalidatePath } from "next/cache";
import { call, RecordsError } from "@/lib/records";
import { errorText } from "@/lib/labels";
import { requireStaff } from "@/lib/session";

export type CloseState = { error?: string };

export async function closeAlert(_: CloseState, form: FormData): Promise<CloseState> {
  const staffId = await requireStaff();
  const id = Number(form.get("id"));
  const note = String(form.get("note") ?? "").trim();
  if (!note) return { error: "צריך לכתוב הערה לפני סגירה" };
  try {
    await call(`/alerts/${id}/close`, { method: "POST", staffId, body: JSON.stringify({ note }) });
  } catch (e) {
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
  revalidatePath("/alerts");
  return {};
}
