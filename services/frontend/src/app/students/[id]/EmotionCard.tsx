"use client";
import { useActionState } from "react";
import { EMOTIONS } from "@/lib/labels";
import { setEmotion, type EmotionState } from "./actions";

type Dial = { state: string; intensity: number; set_by_name: string; set_at: string } | null;

export default function EmotionCard({ studentId, dial, suggested, canSet }:
  { studentId: number; dial: Dial; suggested: string | null; canSet: boolean }) {
  const [state, action, pending] = useActionState<EmotionState, FormData>(setEmotion, {});
  return (
    <section className="card" style={{ display: "grid", gap: 8 }}>
      <h2 style={{ margin: 0 }}>מחוג רגשי</h2>
      <p style={{ margin: 0 }}>
        {dial ? <>מאושר: <strong>{EMOTIONS[dial.state]}</strong> · עוצמה {dial.intensity}
          <span className="muted"> · {dial.set_by_name}, {new Date(dial.set_at).toLocaleDateString("he-IL")}</span></>
          : <span className="muted">לא נקבע (התוכנית תניח &quot;לא ברור&quot;)</span>}
      </p>
      {suggested && <p className="muted" style={{ margin: 0 }}>הצעת ה-AI מההערכה האחרונה: {EMOTIONS[suggested] ?? suggested}</p>}
      <p className="muted" style={{ margin: 0, fontSize: ".88rem" }}>המחוג משפיע רק על ההמלצות בתוכנית הפעולה, לא על רמת הסיכון.</p>
      {canSet && (
        <form action={action} style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
          <input type="hidden" name="student_id" value={studentId} />
          <label>מצב
            <select id="emotion-state" name="state" defaultValue={dial?.state ?? suggested ?? "unclear"}>
              {Object.entries(EMOTIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>עוצמה
            <select id="emotion-intensity" name="intensity" defaultValue={dial?.intensity ?? 2}>
              <option value={1}>1 · נמוכה</option><option value={2}>2 · בינונית</option><option value={3}>3 · גבוהה</option>
            </select>
          </label>
          <button type="submit" disabled={pending}>שמירה</button>
          {state.error && <p className="err" role="alert">{state.error}</p>}
        </form>
      )}
    </section>
  );
}
