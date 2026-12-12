"use client";
import { useActionState, useState } from "react";
import FileName from "@/components/FileName";
import { chooseFirstText, isolateName, REGULATION_FORMATS, uploadProblem } from "@/lib/plan";
import { removeRegulations, uploadRegulations, type SchoolState } from "./actions";

/** Upload or replace the regulations. The browser's file picker (which speaks the browser's language) is hidden
 *  visually; a Hebrew label button opens it, and the chosen file's name is shown next to it. */
export function UploadForm({ replacing, current }: { replacing: boolean; current: string | null }) {
  const [state, action, pending] = useActionState<SchoolState, FormData>(uploadRegulations, {});
  const [problem, setProblem] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const error = problem ?? state.error;
  return (
    <form action={action} noValidate className="upload-form"
      // React empties the form after a successful upload; the shown file name goes with it.
      onReset={() => setChosen(null)}
      onSubmit={(e) => {   // checked here too: a file over the limit would be cut off before the server sees it
        const f = (e.currentTarget.elements.namedItem("file") as HTMLInputElement).files?.[0];
        const p = uploadProblem(f?.name ?? "", f?.size ?? 0);
        setProblem(p);
        if (p) { e.preventDefault(); return; }
        if (replacing && f && !confirm(`להחליף את התקנון הנוכחי${current ? ` "${isolateName(current)}"` : ""} בקובץ "${isolateName(f.name)}"? התוכניות החדשות ייבנו לפי הקובץ החדש.`)) {
          e.preventDefault();
        }
      }}>
      <div className="file-field">
        <input id="regulations-file" name="file" type="file" className="file-input" accept={REGULATION_FORMATS.join(",")}
          aria-describedby="file-chosen file-formats" disabled={pending}
          onChange={(e) => { setChosen(e.target.files?.[0]?.name ?? null); setProblem(null); }} />
        <label htmlFor="regulations-file" className="button secondary file-button">בחירת קובץ</label>
        <span id="file-chosen" className={chosen ? "file-name" : "file-name muted"}>{chosen ? <FileName name={chosen} /> : "לא נבחר קובץ"}</span>
      </div>
      <p className="field-help" id="file-formats">סוגי קבצים: PDF, ‏DOCX, קובץ טקסט (MD) או תמונה (PNG, ‏JPG). עד 10 מ״ב.</p>
      {/* Not an active button before there is a file to send: disabled, with the reason next to it. */}
      <div className="actions">
        <button type="submit" disabled={pending || !chosen} aria-busy={pending || undefined}
          aria-describedby={!pending && !chosen ? "file-needed" : undefined}>
          {pending ? "קוראים את התקנון… (עד שתי דקות)" : replacing ? "החלפת התקנון" : "העלאת התקנון"}
        </button>
        {!pending && !chosen && <p className="field-help" id="file-needed">{chooseFirstText(replacing)}</p>}
      </div>
      {error && <p className="banner bad" role="alert">{error}</p>}
      {!error && state.ok && <p className="banner ok" role="status">{state.ok}</p>}
    </form>
  );
}

export function RemoveForm() {
  const [state, action, pending] = useActionState<SchoolState>(removeRegulations, {});
  return (
    <form action={action}
      onSubmit={(e) => {
        if (!confirm("להסיר את התקנון? התוכניות החדשות ייבנו לפי חוזרי המנכ״ל בלבד. תוכניות קיימות לא ישתנו.")) e.preventDefault();
      }}>
      <div className="actions">
        <button type="submit" className="danger" disabled={pending} aria-busy={pending || undefined}>{pending ? "מסירים…" : "הסרת התקנון"}</button>
      </div>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      {state.ok && <p className="banner ok" role="status">{state.ok}</p>}
    </form>
  );
}
