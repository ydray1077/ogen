"use client";
import { usePathname } from "next/navigation";

const PAGE_NAMES: [string, string][] = [
  ["/students/", "תיק התלמיד"], ["/students", "רשימת התלמידים"], ["/review", "דף ההערכות והאירועים"],
  ["/settings/alerts", "כללי ההתראה שלי"], ["/alerts", "ההתראות"], ["/school", "תקנון בית הספר"],
  ["/admin", "דף התפקידים וההרשאות"], ["/incidents", "טופס התיעוד"], ["/login", "דף הכניסה"],
];

/** The screen-reader status line of the loading skeleton: names the page being loaded. */
export default function LoadingStatus() {
  const path = usePathname();
  const name = path === "/" ? "דף הבית" : PAGE_NAMES.find(([p]) => path.startsWith(p))?.[1] ?? "הדף";
  return <p className="sr-only" role="status">טוענים את {name}…</p>;
}
