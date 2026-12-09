import Link from "next/link";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { GENDERS, levelLabel } from "@/lib/labels";
import { call, type Student } from "@/lib/records";

const CLASSES = ["ז1", "ז2", "ח1", "ח2"];

export default async function Students({ searchParams }: { searchParams: Promise<{ class_name?: string }> }) {
  const me = await currentUser();
  const { class_name } = await searchParams;
  const qs = class_name ? `?class_name=${encodeURIComponent(class_name)}` : "";
  const students = await call<Student[]>(`/students${qs}`, { staffId: me.staff_id });
  return (
    <>
      <Nav me={me} />
      <main>
        <h1>תלמידים</h1>
        <div className="chips">
          <Link className="chip" href="/students">כולם</Link>
          {CLASSES.map((c) => <Link key={c} className="chip" href={`/students?class_name=${encodeURIComponent(c)}`}>{c}</Link>)}
        </div>
        <table className="card">
          <thead><tr><th>שם</th><th>כיתה</th><th>מין</th><th>רמת סיכון</th></tr></thead>
          <tbody>
            {students.map((s) => (
              <tr key={s.id}>
                <td><Link href={`/students/${s.id}`}>{s.name}</Link></td>
                <td>{s.class_name}</td>
                <td>{GENDERS[s.gender] ?? s.gender}</td>
                <td className={s.level === null ? "muted" : ""}>{levelLabel(s.level)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </main>
    </>
  );
}
