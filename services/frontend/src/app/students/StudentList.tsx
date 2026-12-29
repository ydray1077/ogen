"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useRef, useState } from "react";
import RiskBadge from "@/components/RiskBadge";
import { GENDERS } from "@/lib/labels";
import type { Student } from "@/lib/records";
import { classList, filterStudents, shownText, sortStudents, studentsHref } from "@/lib/students";
import AddStudent from "./AddStudent";

type Props = { students: Student[]; className: string | null; attention: boolean; canAdd: boolean };

/** The students list: search by name (on the page), class chips from the data, "needs attention" chip.
 *  The chips are links (?class_name=, ?attention=1), so a filtered list can be shared or bookmarked. */
export default function StudentList({ students, className, attention, canAdd }: Props) {
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const classes = useMemo(() => {
    const list = classList(students);
    return className && !list.includes(className) ? [...list, className] : list;
  }, [students, className]);
  const sorted = useMemo(() => sortStudents(students), [students]);
  const shown = filterStudents(sorted, { className, attention, query });
  const filtering = Boolean(className || attention || query.trim());

  const clear = () => { setQuery(""); router.push("/students", { scroll: false }); };

  return (
    <>
      <header className="page-header">
        <div className="page-header-text title-row">
          <h1>תלמידים</h1>
          <span className="title-count" role="status">{shownText(shown.length, students.length)}</span>
        </div>
        {canAdd && students.length > 0 && (
          <button type="button" className="large" onClick={() => dialog.current?.showModal()}>
            <span aria-hidden="true">+</span> הוספת תלמיד
          </button>
        )}
      </header>
      {canAdd && <AddStudent dialog={dialog} classes={classes} className={className} />}

      {students.length > 0 && <div className="filter-bar">
        <label className="search-field">
          <span className="sr-only">חיפוש תלמיד לפי שם</span>
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="חיפוש לפי שם"
            autoComplete="off" enterKeyHint="search" />
        </label>
        <div className="filter-chips">
          <nav className="chips chips-scroll" aria-label="סינון לפי כיתה">
            <Link className="chip-filter" href={studentsHref(null, attention)} scroll={false}
              aria-current={!className ? "true" : undefined}>כל הכיתות</Link>
            {classes.map((c) => (
              <Link key={c} className="chip-filter" href={studentsHref(c, attention)} scroll={false}
                aria-current={className === c ? "true" : undefined}>{c}</Link>
            ))}
          </nav>
          <div className="chips">
            <Link className="chip-filter" href={studentsHref(className, !attention)} scroll={false}
              aria-current={attention ? "true" : undefined}>רק מי שדורש תשומת לב</Link>
          </div>
        </div>
      </div>}

      {students.length === 0 ? (
        <section className="card">
          <div className="empty">
            <p className="empty-title">אין עדיין תלמידים ברשימה.</p>
            {canAdd
              ? <button type="button" className="large" onClick={() => dialog.current?.showModal()}><span aria-hidden="true">+</span> הוספת תלמיד</button>
              : <p>את התלמידים מוסיפים בעלי ההרשאה &quot;הוספת תלמידים&quot;.</p>}
          </div>
        </section>
      ) : shown.length === 0 ? (
        <section className="card">
          <div className="empty">
            <span className="empty-icon" aria-hidden="true">{attention && !className && !query.trim() ? "✓" : "?"}</span>
            <p className="empty-title">
              {attention && !className && !query.trim()
                ? "אין כרגע תלמידים ברמת \"בסיכון\" ומעלה."
                : "לא נמצאו תלמידים שמתאימים לחיפוש."}
            </p>
            {filtering && <button type="button" className="secondary" onClick={clear}>ניקוי הסינון</button>}
          </div>
        </section>
      ) : (
        <section className="card flush">
          <table className="students-table">
            <thead><tr><th>שם</th><th>כיתה</th><th>רמת סיכון</th><th>מין</th></tr></thead>
            <tbody>
              {shown.map((s) => (
                <tr key={s.id} className="is-link" onClick={(e) => {
                  // The whole row opens the file; the name stays the real (keyboard) link.
                  if ((e.target as HTMLElement).closest("a")) return;
                  router.push(`/students/${s.id}`);
                }}>
                  <td className="st-name"><Link href={`/students/${s.id}`}>{s.name}</Link></td>
                  <td className="st-class">{s.class_name}</td>
                  <td className="st-level"><RiskBadge level={s.level} /></td>
                  <td className="st-gender">{GENDERS[s.gender] ?? s.gender}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </>
  );
}
