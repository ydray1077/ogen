"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

/** `name` (a role just added) and `roleId` (a staff member's new role) are only for the success message. */
export type AdminState = { error?: string; ok?: boolean; name?: string; roleId?: number };

function message(e: unknown): string {
  if (e instanceof RecordsError && e.code === "LAST_ADMIN") return "השינוי לא נשמר: חייב להישאר לפחות איש צוות אחד עם הרשאת \"ניהול תפקידים והרשאות\".";
  if (e instanceof RecordsError && e.code === "ROLE_IN_USE") return "אי אפשר למחוק תפקיד שיש בו אנשי צוות. העבירו אותם קודם לתפקיד אחר.";
  if (e instanceof RecordsError && e.code === "ROLE_EXISTS") return "כבר קיים תפקיד בשם הזה.";
  return errorText(e instanceof RecordsError ? e.status : 500);
}

async function run(fn: (staffId: number) => Promise<unknown>): Promise<AdminState> {
  const staffId = await requireStaff();
  try {
    await fn(staffId);
  } catch (e) {
    return { error: message(e) };
  }
  revalidatePath("/admin/roles");
  return { ok: true };
}

export async function savePermissions(_: AdminState, form: FormData): Promise<AdminState> {
  return run((staffId) => call(`/roles/${Number(form.get("role_id"))}/permissions`, {
    method: "PUT", staffId, body: JSON.stringify({ permissions: form.getAll("permissions").map(String) }) }));
}

export async function addRole(_: AdminState, form: FormData): Promise<AdminState> {
  const name = String(form.get("name") ?? "");
  const out = await run((staffId) => call("/roles", { method: "POST", staffId, body: JSON.stringify({ name }) }));
  return out.ok ? { ...out, name: name.trim() } : out;
}

export async function deleteRole(_: AdminState, form: FormData): Promise<AdminState> {
  return run((staffId) => call(`/roles/${Number(form.get("role_id"))}`, { method: "DELETE", staffId }));
}

export async function setStaffRole(_: AdminState, form: FormData): Promise<AdminState> {
  const out = await run((staffId) => call(`/staff/${Number(form.get("staff_id"))}/role`, {
    method: "PUT", staffId, body: JSON.stringify({ role_id: Number(form.get("role_id")) }) }));
  return out.ok ? { ...out, roleId: Number(form.get("role_id")) } : out;
}
