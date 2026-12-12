import type { Metadata } from "next";
import FileName from "@/components/FileName";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { fmtDate } from "@/lib/labels";
import { modeLabel, oldPlansNote } from "@/lib/plan";
import { call, RecordsError, type Regulations } from "@/lib/records";
import { RemoveForm, UploadForm } from "./Forms";

export const metadata: Metadata = { title: "תקנון בית הספר" };

export default async function SchoolProfile() {
  const me = await currentUser();
  if (!me.permissions.includes("student.view")) {
    return (<><Nav me={me} /><main><Forbidden permission="student.view" /></main></>);
  }
  const canManage = me.permissions.includes("school.manage");
  let regs: Regulations | null = null;
  let unavailable = false;
  try {
    regs = await call<Regulations>("/school/regulations", { staffId: me.staff_id });
  } catch (e) {
    if (!(e instanceof RecordsError && e.code === "NO_REGULATIONS")) unavailable = true;
  }
  return (
    <>
      <Nav me={me} />
      <main className="school-page">
        <header className="page-header">
          <div className="page-header-text">
            <h1>תקנון בית הספר</h1>
            <p className="page-sub">המסמך של בית הספר שעליו נשענות תוכניות הפעולה, לצד חוזרי המנכ״ל.</p>
          </div>
        </header>

        <section className="card" aria-labelledby="regs-why">
          <h2 id="regs-why">למה משמש התקנון</h2>
          <ul className="regs-points">
            <li>תוכניות הפעולה מוסיפות צעדים לפי התקנון, בקטע &quot;צעדים לפי תקנון בית הספר&quot;.</li>
            <li>חוזרי המנכ״ל תמיד גוברים.</li>
            <li>סתירה בין התקנון לחוזר מוצגת בתוכנית, תחת &quot;סתירה עם תקנון בית הספר&quot;.</li>
          </ul>
          <p className="card-sub">העלאת תקנון היא רשות.</p>
        </section>

        <section className="card school-regs" aria-labelledby="regs-current">
          <h2 id="regs-current">התקנון הנוכחי</h2>
          {unavailable && <p className="banner bad" role="alert">שירות התקנון אינו זמין כרגע. נסו לרענן בעוד כמה דקות.</p>}
          {!unavailable && !regs && <p>בית הספר עדיין לא העלה תקנון. התוכניות נבנות לפי חוזרי המנכ״ל בלבד.</p>}
          {regs && (
            <>
              <dl className="regs-meta">
                <div><dt>קובץ</dt><dd><FileName name={regs.filename} /></dd></div>
                <div><dt>הועלה</dt><dd className="num">{fmtDate(regs.uploaded_at)}</dd></div>
              </dl>
              <p>{modeLabel(regs.mode)}</p>
              <p className="card-sub">{oldPlansNote(fmtDate(regs.uploaded_at))}</p>
              <details className="regs-text">
                <summary>הטקסט שהמערכת קראה מהקובץ</summary>
                <p className="field-help">כדאי לוודא שהטקסט נקרא נכון. אם חסרים חלקים, העלו קובץ ברור יותר.</p>
                <div className="regulations-text" dir="auto">{regs.text}</div>
              </details>
            </>
          )}
        </section>

        {canManage && !unavailable && (
          <section className="card" aria-labelledby="regs-upload">
            <h2 id="regs-upload">{regs ? "העלאה והחלפה" : "העלאת התקנון"}</h2>
            <UploadForm replacing={!!regs} current={regs?.filename ?? null} />
          </section>
        )}
        {canManage && !unavailable && regs && (
          <section className="card danger-zone" aria-labelledby="regs-remove">
            <h2 id="regs-remove">הסרת התקנון</h2>
            <p className="card-sub">אחרי ההסרה התוכניות החדשות ייבנו לפי חוזרי המנכ״ל בלבד. תוכניות קיימות לא ישתנו.</p>
            <RemoveForm />
          </section>
        )}
        {!canManage && (
          <p className="muted">העלאה, החלפה והסרה של התקנון שמורות לאנשי צוות עם הרשאת &quot;ניהול תקנון בית הספר&quot;.</p>
        )}
      </main>
    </>
  );
}
