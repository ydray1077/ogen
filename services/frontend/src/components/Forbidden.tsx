import Link from "next/link";
import { PERMISSIONS } from "@/lib/labels";

/** The shared "no access" page body. `permission` names the one permission the page needs, when there is one. */
export default function Forbidden({ permission }: { permission?: string }) {
  const name = permission ? PERMISSIONS[permission] ?? permission : null;
  return (
    <section className="card forbidden" aria-labelledby="forbidden-title">
      <span className="empty-icon" aria-hidden="true">⊘</span>
      <h1 id="forbidden-title">אין לך גישה לדף הזה</h1>
      <p>{name ? `הדף פתוח לאנשי צוות עם הרשאת "${name}". התפקיד שלך לא כולל אותה כרגע.` : "התפקיד שלך לא כולל את ההרשאה לדף הזה."}</p>
      <p className="muted">מנהל המערכת מגדיר הרשאות בדף &quot;תפקידים והרשאות&quot;. אם צריך גישה, פנו אליו.</p>
      <p><Link href="/" className="button secondary">לדף הבית</Link></p>
    </section>
  );
}
