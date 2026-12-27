import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { redFlagsInQueue } from "@/lib/alerts";
import { attempt, openAlerts } from "@/lib/data";
import { ageText } from "@/lib/time";
import AlertList from "../alerts/AlertList";
import { call, type QueueItem, type Student } from "@/lib/records";
import { sortQueue, waitingOnly } from "@/lib/review";
import ReviewList from "./ReviewList";

export const metadata: Metadata = { title: "הערכות ואירועים" };

export default async function ReviewQueue() {
  const me = await currentUser();
  if (!me.permissions.includes("assessment.review")) {
    return (<><Nav me={me} /><main><Forbidden permission="assessment.review" /></main></>);
  }
  // The level now in each file comes from the students list (never from the files themselves: every file load is
  // written to the access log). Without "student.view", or if the list fails, the cards simply do not show it.
  const [items, students, alerts] = await Promise.all([
    call<QueueItem[]>("/review/queue", { staffId: me.staff_id }),
    me.permissions.includes("student.view") ? attempt(() => call<Student[]>("/students", { staffId: me.staff_id })) : null,
    me.permissions.includes("alerts.red_flag") ? attempt(() => openAlerts(me.staff_id)) : null,
  ]);
  // Outside the alerts area, the counselor's red flags wait here, above the assessments.
  const flags = alerts?.ok ? redFlagsInQueue(me.permissions, alerts.data) : [];
  const ages = Object.fromEntries(flags.map((a) => [a.id, ageText(a.created_at)]));
  const inQueue = new Set(items.map((a) => a.student_id));
  const levels: Record<number, number | null> | null = students?.ok
    ? Object.fromEntries(students.data.filter((s) => inQueue.has(s.id)).map((s) => [s.id, s.level]))
    : null;
  const waiting = waitingOnly(items).length;
  return (
    <>
      <Nav me={me} />
      <main>
        <header className="page-header">
          <div className="page-header-text">
            <h1>הערכות ואירועים ({waiting})</h1>
            <p className="page-sub">הערכות סיכון שהמערכת הציעה וממתינות לאישור או לשינוי. רמת הסיכון בתיק משתנה רק אחרי הבדיקה.</p>
            {waiting > 1 && <p className="card-sub">מסודר לפי דחיפות. כרטיס שטיפלתם בו נשאר במקומו עד שתרעננו את הדף.</p>}
          </div>
        </header>
        {flags.length > 0 && (
          <section aria-labelledby="flags-title" className="queue-flags">
            <h2 id="flags-title">דגלים אדומים ({flags.length})</h2>
            <p className="card-sub">נשלחו מיד, בלי לחכות להערכה. סגירת דגל נרשמת אצל כל מי שקיבל אותו.</p>
            <AlertList alerts={flags} canReview canRules={false} ages={ages} />
          </section>
        )}
        <ReviewList items={sortQueue(items)} levels={levels} />
      </main>
    </>
  );
}
