import type { Metadata } from "next";
import Link from "next/link";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { fmtDate } from "@/lib/labels";
import { call, RecordsError, type Alert } from "@/lib/records";
import CloseForm from "./CloseForm";

export const metadata: Metadata = { title: "התראות" };

const KIND: Record<string, string> = { red_flag: "דגל אדום", escalation: "הסלמה", rule: "כלל" };

export default async function Alerts() {
  const me = await currentUser();
  let alerts: Alert[] = [];
  let forbidden = false;
  try {
    alerts = await call<Alert[]>("/alerts?status=open", { staffId: me.staff_id });
  } catch (e) {
    if (e instanceof RecordsError && e.status === 403) forbidden = true;
    else throw e;
  }
  const canClose = me.permissions.includes("assessment.review");
  return (
    <>
      <Nav me={me} />
      <main>
        {forbidden ? <Forbidden /> : <h1>התראות פתוחות</h1>}
        {!forbidden && alerts.length === 0 && <p className="muted">אין התראות פתוחות.</p>}
        {alerts.map((a) => (
          <article key={a.id} className="card" style={{ display: "grid", gap: 8 }}>
            <div><span className={a.kind === "red_flag" ? "flag" : ""}>{KIND[a.kind] ?? a.kind}</span>
              {" · "}<span className="muted">{fmtDate(a.created_at)}</span></div>
            <div>{a.reason}</div>
            {a.student_id && <Link href={`/students/${a.student_id}`}>לתיק התלמיד</Link>}
            {a.kind === "red_flag" && canClose && <CloseForm id={a.id} />}
          </article>
        ))}
      </main>
    </>
  );
}
