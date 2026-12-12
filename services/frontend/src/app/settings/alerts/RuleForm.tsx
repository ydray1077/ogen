"use client";
import { useActionState, useState } from "react";
import { INCIDENT_TYPES, LEVELS, levelOption } from "@/lib/labels";
import { addRule, type RuleState } from "./actions";

export default function RuleForm() {
  const [state, action, pending] = useActionState<RuleState, FormData>(addRule, {});
  const [kind, setKind] = useState("type");
  return (
    <form action={action} className="card">
      <h2 style={{ margin: 0 }}>כלל חדש</h2>
      <label>מתי להתריע
        <select id="rule-kind" name="kind" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="type">כל אירוע מסוג מסוים</option>
          <option value="count">מספר אירועים מסוג מסוים בתקופה</option>
          <option value="level">רמת סיכון מסוימת ומעלה</option>
        </select>
      </label>
      {kind !== "level" && (
        <label>סוג האירוע
          <select id="rule-type" name="type">{Object.entries(INCIDENT_TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        </label>
      )}
      {kind === "count" && (
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <label>לפחות<input id="rule-n" name="n" type="number" min={1} max={50} defaultValue={3} /></label>
          <label>בתוך (ימים)<input id="rule-days" name="days" type="number" min={1} max={365} defaultValue={30} /></label>
        </div>
      )}
      {kind === "level" && (
        <label>מרמה
          <select id="rule-level" name="min_level">{Object.keys(LEVELS).map((k) => <option key={k} value={k}>{levelOption(Number(k))}</option>)}</select>
        </label>
      )}
      {state.error && <p className="err" role="alert">{state.error}</p>}
      <button type="submit" disabled={pending}>הוספת הכלל</button>
    </form>
  );
}
