// What the app bar shows, by permission. The conditions mirror the server's own checks; nothing here grants access.

export type NavMatch = { exact?: string; prefixes?: string[] };
export type NavItem = { key: "home" | "students" | "review" | "alerts" | "school" | "roles"; href: string; label: string; match: NavMatch };

/** The alerts area: its owner and the members she added ("alerts.member" is set by the records service). */
export const canSeeAlerts = (perms: string[]) => perms.includes("alerts.member");

/** The main items, in order (right to left). The record button and the user area are separate. */
export function navItems(perms: string[]): NavItem[] {
  const has = (p: string) => perms.includes(p);
  const items: NavItem[] = [{ key: "home", href: "/", label: "בית", match: { exact: "/" } }];
  if (has("student.view")) items.push({ key: "students", href: "/students", label: "תלמידים", match: { prefixes: ["/students"] } });
  if (has("assessment.review")) items.push({ key: "review", href: "/review", label: "הערכות ואירועים", match: { prefixes: ["/review"] } });
  if (canSeeAlerts(perms)) items.push({ key: "alerts", href: "/alerts", label: "התראות", match: { prefixes: ["/alerts", "/settings/alerts"] } });
  if (has("student.view")) items.push({ key: "school", href: "/school", label: "תקנון בית הספר", match: { prefixes: ["/school"] } });
  if (has("roles.manage")) items.push({ key: "roles", href: "/admin/roles", label: "תפקידים והרשאות", match: { prefixes: ["/admin"] } });
  return items;
}

export function isActive(pathname: string, m: NavMatch): boolean {
  if (m.exact !== undefined) return pathname === m.exact;
  return (m.prefixes ?? []).some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

/** The record button is the current page on the record form and below it ("/incidents/..."), never elsewhere. */
export const recordActive = (pathname: string) => isActive(pathname, { prefixes: ["/incidents"] });

/** The record button's label: both permissions, only incidents, only sessions, or no button.
 *  (The narrow mobile top row shows the short "תיעוד" instead.) */
export function recordLabel(perms: string[]): string | null {
  const inc = perms.includes("incident.create"), ses = perms.includes("session.create");
  if (inc && ses) return "תיעוד אירוע או שיחה";
  if (inc) return "תיעוד אירוע";
  if (ses) return "תיעוד שיחה";
  return null;
}
