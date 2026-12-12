import type { Metadata } from "next";
import Link from "next/link";
import Nav from "@/components/Nav";
import RiskBadge from "@/components/RiskBadge";
import { currentUser } from "@/lib/auth";
import { GENDERS } from "@/lib/labels";
import { call, type Student } from "@/lib/records";

export const metadata: Metadata = { title: "תלמידים" };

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
          <Link className="chip-filter" href="/students" aria-current={!class_name ? "true" : undefined}>כולם</Link>
          {CLASSES.map((c) => (
            <Link key={c} className="chip-filter" href={`/students?class_name=${encodeURIComponent(c)}`}
              aria-current={class_name === c ? "true" : undefined}>{c}</Link>
          ))}
        </div>
        <section className="card flush">
        <table className="table-stack">
          <thead><tr><th>שם</th><th>כיתה</th><th>מין</th><th>רמת סיכון</th></tr></thead>
          <tbody>
            {students.map((s) => (
              <tr key={s.id}>
                <td><Link href={`/students/${s.id}`}>{s.name}</Link></td>
                <td data-label="כיתה">{s.class_name}</td>
                <td data-label="מין">{GENDERS[s.gender] ?? s.gender}</td>
                <td data-label="רמת סיכון"><RiskBadge level={s.level} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        </section>
      </main>
    </>
  );
}
