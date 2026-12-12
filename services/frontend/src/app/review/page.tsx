import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { attempt } from "@/lib/data";
import { call, type QueueItem, type Student } from "@/lib/records";
import { sortQueue, waitingOnly } from "@/lib/review";
import ReviewList from "./ReviewList";

export const metadata: Metadata = { title: "תור בדיקה" };

export default async function ReviewQueue() {
  const me = await currentUser();
  if (!me.permissions.includes("assessment.review")) {
    return (<><Nav me={me} /><main><Forbidden permission="assessment.review" /></main></>);
  }
  // The level now in each file comes from the students list (never from the files themselves: every file load is
  // written to the access log). Without "student.view", or if the list fails, the cards simply do not show it.
  const [items, students] = await Promise.all([
    call<QueueItem[]>("/review/queue", { staffId: me.staff_id }),
    me.permissions.includes("student.view") ? attempt(() => call<Student[]>("/students", { staffId: me.staff_id })) : null,
  ]);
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
            <h1>תור בדיקה ({waiting})</h1>
            <p className="page-sub">הערכות סיכון שהמערכת הציעה וממתינות לאישור או לשינוי. רמת הסיכון בתיק משתנה רק אחרי הבדיקה.</p>
            {waiting > 1 && <p className="card-sub">מסודר לפי דחיפות. כרטיס שטיפלתם בו נשאר במקומו עד שתרעננו את הדף.</p>}
          </div>
        </header>
        <ReviewList items={sortQueue(items)} levels={levels} />
      </main>
    </>
  );
}
