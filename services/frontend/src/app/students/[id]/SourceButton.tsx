"use client";
import { useRef } from "react";
import type { PlanLine } from "@/lib/records";

/** The circular paragraph behind a plan line, shown only on demand, in a dialog. */
export default function SourceButton({ line }: { line: PlanLine }) {
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button type="button" className="secondary small" onClick={() => dialog.current?.showModal()}>
        {line.collection === "psychology" ? `מקור: ${line.publisher || line.circular_title}` : <>מקור בחוזר מנכ&quot;ל {line.circular_number}</>}
      </button>
      <dialog ref={dialog} className="source-dialog" aria-label="מקור בחוזר מנכ״ל"
        onClick={(e) => { if (e.target === dialog.current) dialog.current?.close(); }}>
        <div className="source-body">
          <header>
            {line.collection === "psychology" ? (
              <>
                <strong>{line.circular_title}</strong>
                <div className="muted">{line.publisher} · {line.section}</div>
              </>
            ) : (
              <>
                <strong>חוזר מנכ&quot;ל {line.circular_number}</strong>
                <div className="muted">{line.circular_title}</div>
                <div className="muted">{line.section ? `סעיף ${line.section} · ` : ""}{line.section_title}</div>
              </>
            )}
          </header>
          <blockquote className="quote"><p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{line.quote}</p></blockquote>
          <form method="dialog"><button type="submit">סגירה</button></form>
        </div>
      </dialog>
    </>
  );
}
