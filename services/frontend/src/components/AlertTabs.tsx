import Link from "next/link";

/** The shared head of the alerts pages: the title "התראות" and the tabs (links to the routes). The rules tab for
 *  members of the alerts area, the members tab for its owner ("alerts.manage"). `open` is null when unknown. */
export default function AlertTabs({ active, open, canRules, canManage = false }: {
  active: "open" | "rules" | "members"; open: number | null; canRules: boolean; canManage?: boolean;
}) {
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
        {canManage && (
          <Link href="/alerts/members" className="tab" aria-current={active === "members" ? "page" : undefined}>
            מי רואה את ההתראות
          </Link>
        )}
      </nav>
    </header>
  );
}
