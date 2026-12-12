import { attempt, openAlerts, reviewQueue } from "@/lib/data";
import { redFlagsInQueue } from "@/lib/alerts";
import { waitingOnly } from "@/lib/home";
import { countText } from "@/lib/labels";
import { canSeeAlerts, navItems, recordLabel } from "@/lib/nav";
import type { Me } from "@/lib/records";
import AppBar, { type BarItem } from "./AppBar";

/** The app bar. Items follow the user's permissions; counters load in parallel and simply hide if they fail. */
export default async function Nav({ me }: { me: Me }) {
  const perms = me.permissions;
  const [queue, alerts] = await Promise.all([
    perms.includes("assessment.review") ? attempt(() => reviewQueue(me.staff_id)) : null,
    canSeeAlerts(perms) || perms.includes("alerts.red_flag") ? attempt(() => openAlerts(me.staff_id)) : null,
  ]);
  // Outside the alerts area, open red flags wait at the top of the review queue and count there.
  const queueFlags = alerts?.ok ? redFlagsInQueue(perms, alerts.data).length : 0;

  const items: BarItem[] = navItems(perms).map(({ key, href, label, match }) => {
    // Failed assessments are not counted: there is nothing to review in them until they run again.
    const waiting = key === "review" && queue?.ok ? waitingOnly(queue.data).length : 0;
    const flags = key === "review" ? queueFlags : 0;
    if (waiting + flags > 0) {
      const text = [waiting > 0 && countText(waiting, "הערכה אחת ממתינה לבדיקה", "הערכות ממתינות לבדיקה"),
        flags > 0 && countText(flags, "דגל אדום אחד", "דגלים אדומים")].filter(Boolean).join(", ");
      return { href, label, match, count: waiting + flags, countText: text, urgent: flags > 0 };
    }
    if (key === "alerts" && alerts?.ok && alerts.data.length > 0) {
      const n = alerts.data.length;
      const flags = alerts.data.filter((a) => a.kind === "red_flag").length;
      const text = countText(n, "התראה אחת פתוחה", "התראות פתוחות")
        + (flags > 0 ? `, מהן ${countText(flags, "דגל אדום אחד", "דגלים אדומים")}` : "");
      return { href, label, match, count: n, countText: text, urgent: flags > 0 };
    }
    return { href, label, match };
  });

  return (
    <AppBar items={items} record={recordLabel(perms)} name={me.name} role={me.role}
      canRules={perms.includes("alerts.member")} />
  );
}
