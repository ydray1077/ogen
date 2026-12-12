import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { describeRule, type Rule } from "@/lib/labels";
import { call } from "@/lib/records";
import { deleteRule } from "./actions";
import RuleForm from "./RuleForm";

export const metadata: Metadata = { title: "כללי ההתראה שלי" };

export default async function AlertSettings() {
  const me = await currentUser();
  if (!me.permissions.includes("alerts.receive")) {
    return (<><Nav me={me} /><main><Forbidden permission="alerts.receive" /></main></>);
  }
  const rules = await call<Rule[]>("/alert-rules", { staffId: me.staff_id });
  return (
    <>
      <Nav me={me} />
      <main>
        <h1>הכללים שלי</h1>
        <p className="muted">התראות דגל אדום והסלמה מגיעות תמיד. כאן מוסיפים התראות אישיות נוספות; כל כלל מתריע פעם אחת כשהתנאי מתקיים.</p>
        <section className="card">
          {rules.length === 0 ? <p className="muted">אין כללים אישיים.</p> : (
            <table><tbody>
              {rules.map((r) => (
                <tr key={r.id}>
                  <td>{describeRule(r)}</td>
                  <td style={{ textAlign: "end" }}>
                    <form action={deleteRule}><input type="hidden" name="id" value={r.id} /><button className="danger small" type="submit">מחיקה</button></form>
                  </td>
                </tr>
              ))}
            </tbody></table>
          )}
        </section>
        <RuleForm />
      </main>
    </>
  );
}
