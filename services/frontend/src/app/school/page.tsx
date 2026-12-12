import type { Metadata } from "next";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { fmtDate } from "@/lib/labels";
import { modeLabel } from "@/lib/plan";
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
      <main>
        <header className="feature-band">
          <h1>תקנון בית הספר</h1>
          <p>המסמך של בית הספר שעליו נשענות תוכניות הפעולה, לצד חוזרי המנכ״ל.</p>
        </header>
        <section className="card school-regs" style={{ display: "grid", gap: 12 }}>
          <h2 style={{ margin: 0 }}>תקנון בית הספר</h2>
          <p className="muted" style={{ margin: 0 }}>
            העלאת תקנון היא רשות. כשיש תקנון, תוכניות הפעולה מוסיפות צעדים לפיו, כהשלמה לחוזרי המנכ&quot;ל.
            חוזרי המנכ&quot;ל תמיד גוברים: אם התקנון סותר חוזר, הצעד נקבע לפי החוזר והסתירה מוצגת בתחתית הצעדים.
          </p>
          {unavailable && <p className="banner bad" role="alert">שירות התקנון אינו זמין כרגע. נסו לרענן בעוד כמה דקות.</p>}
          {!unavailable && !regs && <p style={{ margin: 0 }}>בית הספר עדיין לא העלה תקנון. התוכניות נבנות לפי חוזרי המנכ&quot;ל בלבד.</p>}
          {regs && (
            <div style={{ display: "grid", gap: 8 }}>
              <p style={{ margin: 0 }}><strong>קובץ:</strong> <span dir="auto">{regs.filename}</span> · הועלה {fmtDate(regs.uploaded_at)}</p>
              <p className="muted" style={{ margin: 0 }}>{modeLabel(regs.mode)} ({regs.chars.toLocaleString("he-IL")} תווים)</p>
              <details>
                <summary>הטקסט שנקרא מהקובץ (לבדיקה)</summary>
                <div className="regulations-text" dir="auto">{regs.text}</div>
              </details>
            </div>
          )}
          {canManage && !unavailable && (
            <div style={{ display: "grid", gap: 12 }}>
              <UploadForm replacing={!!regs} />
              {regs && <RemoveForm />}
            </div>
          )}
          {!canManage && <p className="muted" style={{ margin: 0 }}>העלאה והסרה של התקנון שמורות לבעלי הרשאת &quot;ניהול תקנון בית הספר&quot;.</p>}
        </section>
      </main>
    </>
  );
}
