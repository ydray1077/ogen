import type { Metadata } from "next";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { call, type Student } from "@/lib/records";
import StudentList from "./StudentList";

export const metadata: Metadata = { title: "תלמידים" };

export default async function Students({ searchParams }: { searchParams: Promise<{ class_name?: string; attention?: string }> }) {
  const me = await currentUser();
  const { class_name, attention } = await searchParams;
  // Always the full list: the class chips come from the data, and the filters run on the page.
  const students = await call<Student[]>("/students", { staffId: me.staff_id });
  return (
    <>
      <Nav me={me} />
      <main>
        <StudentList students={students} className={class_name || null} attention={attention === "1"}
          canAdd={me.permissions.includes("students.manage")} />
      </main>
    </>
  );
}
