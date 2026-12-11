import Link from "next/link";
import { logout } from "@/app/login/actions";
import type { Me } from "@/lib/records";

export default function Nav({ me }: { me: Me }) {
  return (
    <nav>
      <strong>עוגן</strong>
      {(me.permissions.includes("incident.create") || me.permissions.includes("session.create")) && <Link href="/incidents/new">תיעוד</Link>}
      {me.permissions.includes("student.view") && <Link href="/students">תלמידים</Link>}
      {me.permissions.includes("assessment.review") && <Link href="/review">תור בדיקה</Link>}
      <Link href="/alerts">התראות</Link>
      {me.permissions.includes("alerts.receive") && <Link href="/settings/alerts">הכללים שלי</Link>}
      {me.permissions.includes("student.view") && <Link href="/school">פרופיל בית הספר</Link>}
      {me.permissions.includes("roles.manage") && <Link href="/admin/roles">ניהול תפקידים</Link>}
      <span className="who">{me.name} · {me.role}</span>
      <form action={logout}><button className="secondary" type="submit">יציאה</button></form>
    </nav>
  );
}
