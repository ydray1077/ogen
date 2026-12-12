"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { logout } from "@/app/login/actions";
import { isActive, recordActive, type NavMatch } from "@/lib/nav";

export type BarItem = { href: string; label: string; match: NavMatch; count?: number; countText?: string; urgent?: boolean };

type Props = { items: BarItem[]; record: string | null; name: string; role: string; canRules: boolean };

/** Closes a popup on Escape or on a press outside `box`. */
function useDismiss(open: boolean, box: React.RefObject<HTMLElement | null>, close: (byKey: boolean) => void) {
  const latest = useRef(close);
  useEffect(() => { latest.current = close; });
  useEffect(() => {
    if (!open) return;
    const onDown = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) latest.current(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") latest.current(true); };
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("pointerdown", onDown); document.removeEventListener("keydown", onKey); };
  }, [open, box]);
}

function Count({ item }: { item: BarItem }) {
  if (!item.count) return null;
  return (
    <>
      <span className={item.urgent ? "count urgent" : "count"} aria-hidden="true">{item.count}</span>
      <span className="sr-only"> ({item.countText})</span>
    </>
  );
}

function UserLinks({ canRules, onNavigate }: { canRules: boolean; onNavigate: () => void }) {
  return (
    <>
      {canRules && <Link href="/settings/alerts" className="menu-link" onClick={onNavigate}>כללי ההתראה שלי</Link>}
      <form action={logout}><button type="submit" className="quiet menu-link">יציאה</button></form>
    </>
  );
}

/** The app bar: brand, main items with the current page marked, the record button and the user menu.
 *  Below 1024px the items and the user menu move into a drawer opened by "תפריט". */
export default function AppBar({ items, record, name, role, canRules }: Props) {
  const pathname = usePathname();
  const [drawer, setDrawer] = useState(false);
  const [userMenu, setUserMenu] = useState(false);
  const [lastPath, setLastPath] = useState(pathname);
  const bar = useRef<HTMLElement>(null);
  const drawerBox = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const userBox = useRef<HTMLDivElement>(null);
  const userButton = useRef<HTMLButtonElement>(null);

  // Moving to another page closes whatever was open.
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setDrawer(false);
    setUserMenu(false);
  }

  useDismiss(drawer, bar, (byKey) => { setDrawer(false); if (byKey) menuButton.current?.focus(); });
  useDismiss(userMenu, userBox, (byKey) => { setUserMenu(false); if (byKey) userButton.current?.focus(); });

  // On opening, the focus goes to the current page's item. With none (on the record form, whose button is in the
  // bar), to the drawer's list itself: a focus ring on "בית" would look like the current page.
  useEffect(() => {
    if (!drawer) return;
    const box = drawerBox.current;
    (box?.querySelector<HTMLElement>('a[aria-current="page"]') ?? box?.querySelector<HTMLElement>("nav"))?.focus();
  }, [drawer]);

  const current = (m: NavMatch) => (isActive(pathname, m) ? ("page" as const) : undefined);
  const recordCurrent = recordActive(pathname) ? ("page" as const) : undefined;
  const closeAll = () => { setDrawer(false); setUserMenu(false); };

  const links = (cls: string) => items.map((i) => (
    <li key={i.href}>
      <Link href={i.href} className={cls} aria-current={current(i.match)} onClick={closeAll}>
        <span>{i.label}</span><Count item={i} />
      </Link>
    </li>
  ));

  return (
    <header className="app-bar" ref={bar}>
      <div className="app-bar-inner">
        <Link href="/" className="brand" aria-label="עוגן, לדף הבית" onClick={closeAll}>עוגן</Link>
        <nav className="nav-main" aria-label="ניווט ראשי">
          <ul className="nav-links">{links("nav-link")}</ul>
        </nav>
        <div className="bar-end">
          {record && (
            <Link href="/incidents/new" className="button small nav-record" aria-current={recordCurrent} onClick={closeAll}>
              <span className="label-long">{record}</span><span className="label-short">תיעוד</span>
            </Link>
          )}
          <div className="user-area" ref={userBox}>
            <button type="button" className="quiet user-button" ref={userButton} aria-expanded={userMenu}
              aria-controls="user-menu" onClick={() => setUserMenu((o) => !o)}>
              <span className="user-name">{name}</span> <span className="badge">{role}</span>
              <span aria-hidden="true" className="caret">▾</span>
            </button>
            {userMenu && (
              <div id="user-menu" className="user-pop" role="group" aria-label="תפריט המשתמש">
                <p className="user-who">{name} · {role}</p>
                <UserLinks canRules={canRules} onNavigate={closeAll} />
              </div>
            )}
          </div>
          <button type="button" className="quiet menu-button" ref={menuButton} aria-expanded={drawer} aria-controls="nav-drawer"
            onClick={() => setDrawer((o) => !o)}>
            <span aria-hidden="true">{drawer ? "✕" : "☰"}</span>
            <span>{drawer ? "סגירת התפריט" : "תפריט"}</span>
          </button>
        </div>
      </div>
      {/* Dims the page behind the open drawer; a press on it closes the drawer. */}
      {drawer && <div className="drawer-backdrop" aria-hidden="true" onClick={() => setDrawer(false)} />}
      {drawer && (
        <div id="nav-drawer" className="drawer" ref={drawerBox}>
          <nav aria-label="ניווט ראשי" tabIndex={-1} className="drawer-nav">
            <ul className="drawer-links">{links("drawer-link")}</ul>
          </nav>
          <div className="drawer-user" role="group" aria-label="תפריט המשתמש">
            <p className="user-who">{name} · <span className="badge">{role}</span></p>
            <UserLinks canRules={canRules} onNavigate={closeAll} />
          </div>
        </div>
      )}
    </header>
  );
}
