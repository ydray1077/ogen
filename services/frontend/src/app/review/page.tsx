import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { call, type QueueItem } from "@/lib/records";
import { sortQueue } from "@/lib/review";
import ReviewList from "./ReviewList";

export const metadata: Metadata = { title: "תור בדיקה" };

export default async function ReviewQueue() {
  const me = await currentUser();
  if (!me.permissions.includes("assessment.review")) {
    return (<><Nav me={me} /><main><Forbidden permission="assessment.review" /></main></>);
  }
  const items = await call<QueueItem[]>("/review/queue", { staffId: me.staff_id });
  return (
    <>
      <Nav me={me} />
      <main>
        <header className="page-header">
          <div className="page-header-text">
            <h1>תור בדיקה ({items.length})</h1>
            <p className="page-sub">הערכות סיכון שהמערכת הציעה וממתינות לאישור או לשינוי. רמת הסיכון בתיק משתנה רק אחרי הבדיקה.</p>
            {items.length > 1 && (
              <p className="card-sub">הסדר: המלצות להסלמה קודם, אחריהן לפי הצעת המערכת מהגבוהה לנמוכה, ובכל רמה מהישנה לחדשה. הערכות שלא הושלמו בסוף.</p>
            )}
          </div>
        </header>
        <ReviewList items={sortQueue(items)} />
      </main>
    </>
  );
}
