import type { Metadata } from "next";
import AlertTabs from "@/components/AlertTabs";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { attempt, openAlerts } from "@/lib/data";
import { describeRule, type Rule } from "@/lib/labels";
import { call } from "@/lib/records";
import RuleForm from "./RuleForm";
import RuleList from "./RuleList";

export const metadata: Metadata = { title: "כללי ההתראה שלי" };

export default async function AlertSettings() {
  const me = await currentUser();
  if (!me.permissions.includes("alerts.receive")) {
    return (<><Nav me={me} /><main><Forbidden permission="alerts.receive" /></main></>);
  }
  // The open-alerts count for the first tab is the app bar's own request (cached for this page load).
  const [rules, open] = await Promise.all([
    call<Rule[]>("/alert-rules", { staffId: me.staff_id }),
    attempt(() => openAlerts(me.staff_id)),
  ]);
  return (
    <>
      <Nav me={me} />
      <main>
        <AlertTabs active="rules" open={open.ok ? open.data.length : null} canRules />
        <p className="page-sub rules-intro">
          התראות דגל אדום והסלמה מגיעות בלי הגדרה. כאן מוסיפים התראות שרק אתם תקבלו. כל כלל בודק כל תלמיד בנפרד
          ומתריע פעם אחת, כשהתנאי מתחיל להתקיים.
        </p>
        <div className="grid-2 rules-grid">
          <RuleForm />
          <RuleList rules={rules.map((r) => ({ id: r.id, text: describeRule(r) }))} />
        </div>
      </main>
    </>
  );
}
