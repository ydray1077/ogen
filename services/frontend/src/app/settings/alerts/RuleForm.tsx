"use client";
import { startTransition, useActionState, useState, type FormEvent } from "react";
import { hasSameRule, INCIDENT_TYPES, LEVELS, levelOption, ruleProblem, rulePreview, type Rule } from "@/lib/labels";
import { addRule, type RuleState } from "./actions";

// Short enough to show whole in the select on a 390px phone.
const KINDS: Record<Rule["kind"], string> = {
  type: "כשמתועד אירוע מסוג מסוים",
  count: "כשתלמיד צובר כמה אירועים",
  level: "כשרמת הסיכון של תלמיד עולה",
};

const DUPLICATE = "כלל זהה כבר קיים ברשימה.";

/** "כלל חדש". Every field is controlled, and the action is dispatched without React's form reset, so the fields
 *  on screen always match "מתי לקבל התראה" (the reset used to set the select back while the old fields stayed).
 *  A rule identical to one in `rules` is not sent. `showResult` is false once a rule was deleted after this form's
 *  last result; `onSent` tells the page that this form acted last. */
export default function RuleForm({ rules, showResult, onSent }: {
  rules: Pick<Rule, "kind" | "params">[]; showResult: boolean; onSent: () => void;
}) {
  const [state, action, pending] = useActionState<RuleState, FormData>(addRule, {});
  const [kind, setKind] = useState<Rule["kind"]>("type");
  const [type, setType] = useState("violence");
  const [n, setN] = useState("3");
  const [days, setDays] = useState("30");
  const [level, setLevel] = useState("3");
  const [problem, setProblem] = useState<string | null>(null);
  const [dupTried, setDupTried] = useState(false);
  // A success message belongs to the rule just added: it goes away when the form is changed.
  const [savedShown, setSavedShown] = useState(false);
  const change = <T,>(set: (v: T) => void) => (v: T) => { set(v); setSavedShown(false); setProblem(null); setDupTried(false); };

  const draft: Pick<Rule, "kind" | "params"> = {
    kind, params: kind === "level" ? { min_level: Number(level) } : kind === "count" ? { type, n, days } : { type },
  };
  const preview = rulePreview(draft);
  const duplicate = hasSameRule(rules, draft);
  // Shown only while it is still true (deleting the existing rule takes it away).
  const dupShown = dupTried && duplicate;

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const p = ruleProblem(kind, n, days);
    setProblem(p);
    if (p) return;
    if (duplicate) {
      setDupTried(true);
      setSavedShown(false);
      return;
    }
    const data = new FormData(e.currentTarget);
    setSavedShown(true);
    onSent();
    startTransition(() => action(data));
  };
  const error = problem ?? (showResult ? state.error : undefined);
  const saved = showResult && savedShown && !pending && Boolean(state.ok) && !error;

  return (
    <form action={action} onSubmit={onSubmit} noValidate className="card rule-form" aria-labelledby="rule-form-title">
      <h2 id="rule-form-title">כלל חדש</h2>
      <label>מתי לקבל התראה
        <select id="rule-kind" name="kind" value={kind} onChange={(e) => change(setKind)(e.target.value as Rule["kind"])}>
          {Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </label>
      {kind !== "level" && (
        <label>סוג האירוע
          <select id="rule-type" name="type" value={type} onChange={(e) => change(setType)(e.target.value)}>
            {Object.entries(INCIDENT_TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
      )}
      {kind === "count" && (
        <>
          <div className="field-pair">
            <label>מספר אירועים
              <input id="rule-n" name="n" type="number" inputMode="numeric" min={1} max={50} value={n}
                aria-invalid={problem ? true : undefined} onChange={(e) => change(setN)(e.target.value)} />
            </label>
            <label>בתוך כמה ימים
              <input id="rule-days" name="days" type="number" inputMode="numeric" min={1} max={365} value={days}
                aria-invalid={problem ? true : undefined} onChange={(e) => change(setDays)(e.target.value)} />
            </label>
          </div>
          <p className="field-help">נספרים רק אירועים חריגים שהתלמיד מופיע בהם, לא שיחות.</p>
        </>
      )}
      {kind === "level" && (
        <>
          <label>מרמת סיכון
            <select id="rule-level" name="min_level" value={level} onChange={(e) => change(setLevel)(e.target.value)}>
              {Object.keys(LEVELS).map((k) => <option key={k} value={k}>{levelOption(Number(k))}</option>)}
            </select>
          </label>
          {/* Level 1: every level is 1 or more, so services/records/rules.py fires it only when a student gets a level
              for the first time (no earlier level). */}
          <p className="field-help">{level === "1"
            ? "ברמה 1 ההתראה תגיע רק כשנקבעת לתלמיד רמת סיכון בפעם הראשונה, בכל רמה."
            : "נבדק כשרמת הסיכון נקבעת בבדיקת הערכה."}</p>
        </>
      )}
      <p className="rule-preview" aria-live="polite">
        {/* After "הוספת הכלל" the fields still show the rule just added: no longer "not saved". */}
        <span className="rule-preview-label">{saved ? "הכלל שנוסף" : "תצוגה מקדימה, עדיין לא נשמר"}</span>
        <span>{preview}</span>
      </p>
      <div className="actions">
        <button type="submit" disabled={pending} aria-busy={pending || undefined}
          aria-describedby={dupShown ? "rule-duplicate" : undefined}>{pending ? "מוסיפים…" : "הוספת הכלל"}</button>
        {dupShown && <p className="field-error" id="rule-duplicate" role="alert">{DUPLICATE}</p>}
      </div>
      {error && <p className="banner bad" role="alert">{error}</p>}
      <div className="live-slot" role="status">
        {saved && (
          <p className="banner ok"><strong>הכלל נוסף.</strong> ההתראות יגיעו על תיעודים ובדיקות מעכשיו והלאה.</p>
        )}
      </div>
    </form>
  );
}
