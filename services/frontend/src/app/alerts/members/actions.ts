"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

export type MemberState = { error?: string; done?: string };

/** Adds or removes one staff member of the alerts area (the owner only; the records service checks). */
export async function changeMember(_: MemberState, form: FormData): Promise<MemberState> {
  const staffId = await requireStaff();
  const id = Number(form.get("staff_id"));
  const remove = form.get("op") === "remove";
  if (!Number.isInteger(id) || id <= 0) return { error: "יש לבחור איש צוות." };
  try {
    await call(remove ? `/alerts/members/${id}` : "/alerts/members",
      remove ? { method: "DELETE", staffId } : { method: "POST", staffId, body: JSON.stringify({ staff_id: id }) });
  } catch (e) {
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
  revalidatePath("/alerts/members");
  return { done: remove ? "הוסר מאזור ההתראות." : "נוסף לאזור ההתראות. ההתראות הפתוחות הועתקו אליו." };
}
