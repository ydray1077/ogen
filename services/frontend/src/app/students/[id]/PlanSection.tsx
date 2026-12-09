"use client";
import { useActionState } from "react";
import { fmtDate, INCIDENT_TYPES } from "@/lib/labels";
import type { Plan, PlanLine } from "@/lib/records";
import { buildPlan, type BuildState } from "./actions";
import SourceButton from "./SourceButton";

const HATS: Record<string, string> = { authoritative: "סמכותי", responsible: "אחראי", therapeutic: "טיפולי" };
const HAT_ORDER = ["authoritative", "responsible", "therapeutic"];

const GROUPS: { kind: PlanLine["kind"]; title: string }[] = [
  { kind: "must", title: "חובה" },
  { kind: "must_not", title: "אסור" },
  { kind: "recommended", title: "מומלץ" },
];

export default function PlanSection({ studentId, plan, canBuild }: { studentId: number; plan: Plan | null; canBuild: boolean }) {
  const [state, action, pending] = useActionState<BuildState, FormData>(buildPlan, {});
  return (
    <section className="card" style={{ display: "grid", gap: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <h2 style={{ margin: 0 }}>תוכנית פעולה</h2>
        {canBuild && (
          <form action={action}>
            <input type="hidden" name="student_id" value={studentId} />
            <button type="submit" disabled={pending}>{pending ? "בונה תוכנית… (עד שתי דקות)" : plan ? "בניית תוכנית מעודכנת" : "בניית תוכנית פעולה"}</button>
          </form>
        )}
      </div>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      {!plan && <p className="muted">עדיין לא נבנתה תוכנית לתלמיד הזה.</p>}
      {plan && (
        <>
          <p className="muted">גרסה {plan.version} · {fmtDate(plan.created_at)}</p>
          {GROUPS.map(({ kind, title }) => {
            const lines = plan.lines.filter((l) => l.kind === kind)
              .sort((a, b) => HAT_ORDER.indexOf(a.hat ?? "") - HAT_ORDER.indexOf(b.hat ?? ""));
            return (
              <div key={kind} style={{ display: "grid", gap: 8 }}>
                <h3 style={{ margin: 0 }}>{title}</h3>
                {lines.length === 0 && <p className="muted">אין שורות בחלק הזה.</p>}
                {lines.map((l, i) => (
                  <div key={`${kind}-${i}`} className="plan-line">
                    <p style={{ margin: 0, fontWeight: 500 }}>
                      {l.hat && <span className="chip" style={{ marginInlineEnd: 6 }}>{HATS[l.hat]}</span>}
                      {l.text}
                    </p>
                    {l.entry && (
                      <p className="muted" style={{ margin: 0, fontSize: ".88rem" }}>
                        בעקבות {l.entry.kind === "session" ? "שיחה" : "אירוע חריג"} מ-{new Date(l.entry.date).toLocaleDateString("he-IL")}
                        {l.entry.kind !== "session" && l.entry.types.length > 0 && <> · {l.entry.types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</>}
                      </p>
                    )}
                    <div><SourceButton line={l} /></div>
                  </div>
                ))}
              </div>
            );
          })}
          {plan.removed_lines > 0 && <p className="muted">{plan.removed_lines} שורות הוסרו כי לא נמצא להן מקור מתאים</p>}
          {plan.not_found_types.length > 0 && (
            <p className="muted">לא נמצא חוזר עבור: {plan.not_found_types.map((t) => INCIDENT_TYPES[t] ?? t).join(", ")}</p>
          )}
        </>
      )}
    </section>
  );
}
