import type { Metadata } from "next";
import AlertTabs from "@/components/AlertTabs";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { attempt, openAlerts } from "@/lib/data";
import { describeRule, RULES_WHEN, type Rule } from "@/lib/labels";
import { call } from "@/lib/records";
import RulesPanel from "./RulesPanel";

export const metadata: Metadata = { title: "כללי ההתראה שלי" };

export default async function AlertSettings() {
  const me = await currentUser();
  if (!me.permissions.includes("alerts.member")) {
    return (<><Nav me={me} /><main><Forbidden /></main></>);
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
        <AlertTabs active="rules" open={open.ok ? open.data.length : null} canRules canManage={me.permissions.includes("alerts.manage")} />
        <p className="page-sub rules-intro">
          התראות דגל אדום והסלמה מגיעות בלי הגדרה. כאן מוסיפים התראות שרק אתם תקבלו. {RULES_WHEN}
        </p>
        <RulesPanel rules={rules.map((r) => ({ id: r.id, kind: r.kind, params: r.params, text: describeRule(r) }))} />
      </main>
    </>
  );
}
