"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

export type AdminState = { error?: string; ok?: boolean };

function message(e: unknown): string {
  if (e instanceof RecordsError && e.code === "LAST_ADMIN") return "לא ניתן: חייב להישאר לפחות איש צוות אחד עם הרשאת ניהול תפקידים";
  if (e instanceof RecordsError && e.code === "ROLE_IN_USE") return "יש אנשי צוות בתפקיד הזה; העבירו אותם קודם";
  if (e instanceof RecordsError && e.code === "ROLE_EXISTS") return "כבר קיים תפקיד בשם הזה";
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
  return run((staffId) => call("/roles", { method: "POST", staffId, body: JSON.stringify({ name: String(form.get("name") ?? "") }) }));
}

export async function deleteRole(_: AdminState, form: FormData): Promise<AdminState> {
  return run((staffId) => call(`/roles/${Number(form.get("role_id"))}`, { method: "DELETE", staffId }));
}

export async function setStaffRole(_: AdminState, form: FormData): Promise<AdminState> {
  return run((staffId) => call(`/staff/${Number(form.get("staff_id"))}/role`, {
    method: "PUT", staffId, body: JSON.stringify({ role_id: Number(form.get("role_id")) }) }));
}
