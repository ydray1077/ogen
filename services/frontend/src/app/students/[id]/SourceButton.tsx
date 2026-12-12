"use client";
import { useRef } from "react";
import { inForce, quoteParts, tidyParts } from "@/lib/plan";
import type { PlanLine } from "@/lib/records";

/** The name of the source behind a plan line: a circular, the school regulations, or a professional publisher. */
function sourceName(line: PlanLine): string {
  if (line.collection === "psychology") return line.publisher || line.circular_title;
  if (line.collection === "regulations") return "תקנון בית הספר";
  return `חוזר מנכ״ל ${line.circular_number}`;
}

/** The paragraph behind a plan line, shown only on demand, in a dialog. The yellow marks are the sentences
 *  the step is based on, and must stay clearly visible. */
export default function SourceButton({ line }: { line: PlanLine }) {
  const dialog = useRef<HTMLDialogElement>(null);
  // Split on the raw quote first (the highlight offsets count it), then tidy each part for reading.
  const parts = tidyParts(quoteParts(line.quote, line.highlights));
  const marked = parts.some((p) => p.mark);
  const name = sourceName(line);
  return (
    <>
      <button type="button" className="secondary small source-button" onClick={() => dialog.current?.showModal()}>
        על מה הצעד מבוסס? {name}
      </button>
      <dialog ref={dialog} className="source-dialog" aria-label={`על מה הצעד מבוסס: ${name}`}
        onClick={(e) => { if (e.target === dialog.current) dialog.current?.close(); }}>
        <header className="dialog-header">
          <div>
            {line.collection === "regulations" ? (
              <>
                <p className="dialog-title">תקנון בית הספר</p>
                <p className="muted">סעיף {line.section}{line.section_title ? ` · ${line.section_title}` : ""}</p>
              </>
            ) : line.collection === "psychology" ? (
              <>
                <p className="dialog-title">{line.circular_title}</p>
                <p className="muted">{line.publisher} · {line.section}</p>
              </>
            ) : (
              <>
                <p className="dialog-title">חוזר מנכ״ל {line.circular_number}</p>
                <p className="muted dialog-meta-wide">{line.circular_title}</p>
                <p className="muted dialog-meta-line">{line.section ? `סעיף ${line.section} · ` : ""}{line.section_title}</p>
                {line.effective_date && <p className="muted dialog-meta-wide">בתוקף מ־{inForce(line.effective_date)}</p>}
              </>
            )}
          </div>
          <form method="dialog"><button type="submit" className="quiet dialog-close-top"><span aria-hidden="true">✕</span> סגירה</button></form>
        </header>
        <div className="source-body">
          {/* On a phone the header keeps one meta line (the section); the rest moves here, into the scrolling body. */}
          {line.collection !== "regulations" && line.collection !== "psychology" && (
            <div className="dialog-meta-narrow">
              <p>{line.circular_title}</p>
              {line.effective_date && <p>בתוקף מ־{inForce(line.effective_date)}</p>}
            </div>
          )}
          {marked ? (
            <p className="muted"><span className="legend-swatch" aria-hidden="true" />מסומן בצהוב: המשפטים שעליהם הצעד נשען.</p>
          ) : (
            <p className="muted">בקטע הזה לא סומנו משפטים מסוימים. הצעד נשען על הקטע כולו.</p>
          )}
          <blockquote className="quote">
            <p className="pre">
              {parts.map((p, i) => (p.mark ? <mark key={i} className="basis">{p.text}</mark> : <span key={i}>{p.text}</span>))}
            </p>
          </blockquote>
        </div>
      </dialog>
    </>
  );
}
