"use client";
import { useActionState } from "react";
import { REGULATION_FORMATS } from "@/lib/plan";
import { removeRegulations, uploadRegulations, type SchoolState } from "./actions";

export function UploadForm({ replacing }: { replacing: boolean }) {
  const [state, action, pending] = useActionState<SchoolState, FormData>(uploadRegulations, {});
  return (
    <form action={action} style={{ display: "grid", gap: 8 }}>
      <label htmlFor="regulations-file">{replacing ? "החלפת התקנון בקובץ חדש" : "העלאת תקנון"}</label>
      <input id="regulations-file" name="file" type="file" accept={REGULATION_FORMATS.join(",")} required />
      <p className="muted" style={{ margin: 0 }}>PDF, MD, DOCX או תמונה (PNG, JPG), עד 10 MB.</p>
      <div><button type="submit" disabled={pending}>{pending ? "קורא את התקנון… (עד שתי דקות)" : replacing ? "החלפה" : "העלאה"}</button></div>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      {state.ok && <p className="banner ok" role="status">{state.ok}</p>}
    </form>
  );
}

export function RemoveForm() {
  const [state, action, pending] = useActionState<SchoolState>(removeRegulations, {});
  return (
    <form action={action}
      onSubmit={(e) => { if (!confirm("להסיר את התקנון? התוכניות החדשות ייבנו לפי חוזרי המנכ\"ל בלבד.")) e.preventDefault(); }}>
      <button type="submit" className="secondary" disabled={pending}>{pending ? "מסיר…" : "הסרת התקנון"}</button>
      {state.error && <p className="banner bad" role="alert">{state.error}</p>}
      {state.ok && <p className="banner ok" role="status">{state.ok}</p>}
    </form>
  );
}
