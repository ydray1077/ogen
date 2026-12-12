"use client";
import { useActionState, useState } from "react";
import { LEVELS, levelOption } from "@/lib/labels";
import { reviewAssessment, type ReviewState } from "./actions";

export default function ReviewForm({ id, level, escalate }: { id: number; level: number; escalate: boolean }) {
  const [state, action, pending] = useActionState<ReviewState, FormData>(reviewAssessment, {});
  const [lvl, setLvl] = useState(level);
  const [esc, setEsc] = useState(escalate);
  const changed = lvl !== level || esc !== escalate;
  if (state.done) return <p className="banner ok">נשמר</p>;
  return (
    <form action={action} style={{ display: "grid", gap: 8 }}>
      <input type="hidden" name="id" value={id} />
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
        <label>רמה סופית
          <select id={`level-${id}`} name="final_level" value={lvl} onChange={(e) => setLvl(Number(e.target.value))}>
            {Object.keys(LEVELS).map((k) => <option key={k} value={k}>{levelOption(Number(k))}</option>)}
          </select>
        </label>
        <label style={{ display: "flex", gap: 6, alignItems: "center", fontWeight: 400 }}>
          <input type="checkbox" id={`esc-${id}`} name="final_escalate" checked={esc} onChange={(e) => setEsc(e.target.checked)} />
          להסלים להנהלה
        </label>
      </div>
      {changed && (
        <label>סיבת השינוי (חובה)
          <input id={`reason-${id}`} name="reason" required placeholder="למשל: שוחחתי עם ההורים, המצב יציב" />
        </label>
      )}
      {state.error && <p className="err" role="alert">{state.error}</p>}
      <button type="submit" disabled={pending}>{changed ? "שמירת שינוי" : "אישור ההערכה"}</button>
    </form>
  );
}
