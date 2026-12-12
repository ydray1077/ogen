import Link from "next/link";

/** The shared head of the two alerts pages: the title "התראות" and the tabs (links to the two routes).
 *  The rules tab only for staff who may define rules ("alerts.receive"). `open` is null when the count is unknown. */
export default function AlertTabs({ active, open, canRules }: { active: "open" | "rules"; open: number | null; canRules: boolean }) {
  return (
    <header className="page-header alerts-head">
      <div className="page-header-text">
        <h1>התראות</h1>
      </div>
      <nav className="tabs" aria-label="התראות">
        <Link href="/alerts" className="tab" aria-current={active === "open" ? "page" : undefined}>
          התראות פתוחות{open !== null && ` (${open})`}
        </Link>
        {canRules && (
          <Link href="/settings/alerts" className="tab" aria-current={active === "rules" ? "page" : undefined}>
            כללי ההתראה שלי
          </Link>
        )}
      </nav>
    </header>
  );
}
