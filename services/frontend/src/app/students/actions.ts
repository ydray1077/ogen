"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { call, RecordsError, type Student } from "@/lib/records";
import { requireStaff } from "@/lib/session";
import { studentProblems, type StudentProblems } from "@/lib/students";

export type AddState = {
  problems?: StudentProblems; error?: string;
  /** The student already in this class, when the add was refused. */
  existing?: { id: number; name: string; className: string };
  added?: { id: number; name: string; className: string };
};

export async function addStudent(_: AddState, form: FormData): Promise<AddState> {
  const staffId = await requireStaff();
  const name = String(form.get("name") ?? ""), className = String(form.get("class_name") ?? "");
  const problems = studentProblems(name, className);
  if (problems.name || problems.className) return { problems };
  let s: Student;
  try {
    s = await call<Student>("/students", { method: "POST", staffId, body: JSON.stringify({ name, class_name: className }) });
  } catch (e) {
    if (e instanceof RecordsError && e.code === "STUDENT_EXISTS") {
      return { existing: { id: Number(e.details.student_id), name: name.trim(), className: className.trim() } };
    }
    return { error: errorText(e instanceof RecordsError ? e.status : 500) };
  }
  revalidatePath("/students");
  return { added: { id: s.id, name: s.name, className: s.class_name } };
}
