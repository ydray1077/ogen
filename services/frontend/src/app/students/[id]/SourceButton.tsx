"use client";
import { useRef } from "react";
import { inForce, quoteParts } from "@/lib/plan";
import type { PlanLine } from "@/lib/records";

/** The circular paragraph behind a plan line, shown only on demand, in a dialog. */
export default function SourceButton({ line }: { line: PlanLine }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const parts = quoteParts(line.quote, line.highlights);
  const marked = parts.some((p) => p.mark);
  return (
    <>
      <button type="button" className="secondary small" onClick={() => dialog.current?.showModal()}>
        {line.collection === "psychology" ? `מקור: ${line.publisher || line.circular_title}`
          : line.collection === "regulations" ? `מקור בתקנון בית הספר, סעיף ${line.section}`
          : <>מקור בחוזר מנכ&quot;ל {line.circular_number}</>}
      </button>
      <dialog ref={dialog} className="source-dialog"
        aria-label={line.collection === "regulations" ? "מקור בתקנון בית הספר" : line.collection === "psychology" ? "מקור מקצועי" : "מקור בחוזר מנכ״ל"}
        onClick={(e) => { if (e.target === dialog.current) dialog.current?.close(); }}>
        <div className="source-body">
          <header>
            {line.collection === "regulations" ? (
              <>
                <strong>תקנון בית הספר</strong>
                <div className="muted">סעיף {line.section}{line.section_title ? ` · ${line.section_title}` : ""}</div>
              </>
            ) : line.collection === "psychology" ? (
              <>
                <strong>{line.circular_title}</strong>
                <div className="muted">{line.publisher} · {line.section}</div>
              </>
            ) : (
              <>
                <strong>חוזר מנכ&quot;ל {line.circular_number}</strong>
                <div className="muted">{line.circular_title}</div>
                <div className="muted">{line.section ? `סעיף ${line.section} · ` : ""}{line.section_title}</div>
                {line.effective_date && <div className="muted">בתוקף מ־{inForce(line.effective_date)}</div>}
              </>
            )}
          </header>
          {marked && <p className="muted" style={{ margin: 0 }}>מסומן בצהוב: המשפטים שעליהם הצעד נשען.</p>}
          <blockquote className="quote">
            <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>
              {parts.map((p, i) => (p.mark ? <mark key={i} className="basis">{p.text}</mark> : <span key={i}>{p.text}</span>))}
            </p>
          </blockquote>
          <form method="dialog"><button type="submit">סגירה</button></form>
        </div>
      </dialog>
    </>
  );
}
