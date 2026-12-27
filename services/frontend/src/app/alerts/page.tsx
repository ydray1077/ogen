import type { Metadata } from "next";
import Link from "next/link";
import AlertTabs from "@/components/AlertTabs";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { ALERT_KIND, ALERT_KIND_HELP, alertBadgeClass, alertKindsFor } from "@/lib/alerts";
import { currentUser } from "@/lib/auth";
import { openAlerts } from "@/lib/data";
import { sortAlerts } from "@/lib/home";
import { RecordsError, type Alert } from "@/lib/records";
import { ageText } from "@/lib/time";
import AlertList from "./AlertList";

export const metadata: Metadata = { title: "התראות" };

export default async function Alerts() {
  const me = await currentUser();
  if (!me.permissions.includes("alerts.member")) {
    return (
      <>
        <Nav me={me} />
        <main>
          <section className="card" aria-labelledby="outside-title">
            <h1 id="outside-title">התראות</h1>
            <p>אזור ההתראות שייך להנהלה. המנהלת מחליטה מי מצוות בית הספר רואה אותו.</p>
            {me.permissions.includes("alerts.red_flag") && me.permissions.includes("assessment.review") && (
              <p><Link href="/review" className="forward">הדגלים האדומים שלך מופיעים בראש הדף &quot;הערכות ואירועים&quot;</Link></p>
            )}
          </section>
        </main>
      </>
    );
  }
  let alerts: Alert[] = [];
  let forbidden = false;
  try {
    // The same request as the app bar's counter (cached for this page load).
    alerts = await openAlerts(me.staff_id);
  } catch (e) {
    if (e instanceof RecordsError && e.status === 403) forbidden = true;
    else throw e;
  }
  if (forbidden) return (<><Nav me={me} /><main><Forbidden /></main></>);
  const has = (p: string) => me.permissions.includes(p);
  const kinds = alertKindsFor(me.permissions);
  // Ages are worked out here, on the server, so the text is the same on the server and in the browser.
  const ages = Object.fromEntries(alerts.map((a) => [a.id, ageText(a.created_at)]));
  return (
    <>
      <Nav me={me} />
      <main>
        <AlertTabs active="open" open={alerts.length} canRules canManage={has("alerts.manage")} />
        {kinds.length > 0 && (
          <section aria-label="סוגי ההתראות" className="kind-legend">
            <ul>
              {kinds.map((k) => (
                <li key={k}><span className={alertBadgeClass(k)}>{ALERT_KIND[k]}</span> <span>{ALERT_KIND_HELP[k]}</span></li>
              ))}
            </ul>
          </section>
        )}
        <AlertList alerts={sortAlerts(alerts)} canReview={has("assessment.review")} canRules ages={ages} />
      </main>
    </>
  );
}
