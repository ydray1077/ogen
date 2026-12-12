"use client";
import { useState } from "react";
import { deleteRule } from "./actions";

/** "הכללים הפעילים שלי": each rule with a destructive "מחיקה" that asks first. */
export default function RuleList({ rules }: { rules: { id: number; text: string }[] }) {
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  return (
    <section className="card" aria-labelledby="rules-title">
      <div className="card-header">
        <h2 id="rules-title">הכללים הפעילים שלי ({rules.length})</h2>
      </div>
      <div className="live-slot" role="status">{message?.ok && <p className="banner ok">{message.text}</p>}</div>
      {message && !message.ok && <p className="banner bad" role="alert">{message.text}</p>}
      {rules.length === 0 ? (
        <div className="empty">
          <span className="empty-icon" aria-hidden="true">✓</span>
          <p className="empty-title">עדיין אין לך כללי התראה אישיים.</p>
          <p>הוסיפו כלל ראשון בטופס.</p>
        </div>
      ) : (
        <ul className="row-list">
          {rules.map((r) => (
            <li key={r.id} className="row rule-row">
              <span className="rule-text">{r.text}</span>
              <form className="rule-delete"
                action={async (form: FormData) => {
                  setBusy(r.id);
                  setMessage(null);
                  const { ok } = await deleteRule(form);
                  setBusy(null);
                  setMessage(ok ? { ok, text: "הכלל נמחק." } : { ok, text: "הכלל לא נמחק בגלל תקלה. נסו שוב בעוד רגע." });
                }}
                onSubmit={(e) => {
                  if (!confirm(`למחוק את הכלל "${r.text}"? לא תקבלו יותר התראות לפיו. התראות שכבר הגיעו יישארו.`)) e.preventDefault();
                }}>
                <input type="hidden" name="id" value={r.id} />
                <button type="submit" className="danger small" disabled={busy === r.id} aria-busy={busy === r.id || undefined}
                  aria-label={`מחיקת הכלל: ${r.text}`}>
                  {busy === r.id ? "מוחקים…" : "מחיקה"}
                </button>
              </form>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
