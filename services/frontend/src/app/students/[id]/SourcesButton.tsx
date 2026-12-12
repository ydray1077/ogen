"use client";
import { useRef } from "react";
import { tidyText, unmarkedSourcesNote } from "@/lib/plan";
import type { Recommendation } from "@/lib/records";

/** All the sources behind the recommendation, in one dialog, on demand. */
export default function SourcesButton({ sources }: { sources: Recommendation["sources"] }) {
  const dialog = useRef<HTMLDialogElement>(null);
  if (sources.length === 0) return null;
  const note = unmarkedSourcesNote(sources);
  return (
    <>
      <button type="button" className="secondary small" onClick={() => dialog.current?.showModal()}>
        מקורות ההמלצה ({sources.length})
      </button>
      <dialog ref={dialog} className="source-dialog" aria-label="על מה ההמלצה מבוססת"
        onClick={(e) => { if (e.target === dialog.current) dialog.current?.close(); }}>
        <header className="dialog-header">
          <div><p className="dialog-title">על מה ההמלצה מבוססת</p></div>
          <form method="dialog"><button type="submit" className="quiet dialog-close-top"><span aria-hidden="true">✕</span> סגירה</button></form>
        </header>
        <div className="source-body">
          {note && <p className="muted">{note}</p>}
          {sources.map((s) => (
            <section key={s.chunk_id} className="source-item">
              <header>
                <strong>{s.collection === "psychology" ? s.circular_title
                  : s.collection === "regulations" ? "תקנון בית הספר" : <>חוזר מנכ״ל {s.circular_number}</>}</strong>
                <div className="muted">{s.collection === "psychology" ? `${s.publisher} · ${s.section}`
                  : s.collection === "regulations" ? `סעיף ${s.section}${s.section_title ? ` · ${s.section_title}` : ""}`
                  : `${s.circular_title} · ${s.section ? `סעיף ${s.section} · ` : ""}${s.section_title}`}</div>
              </header>
              <blockquote className="quote"><p className="pre">{tidyText(s.quote).trim()}</p></blockquote>
            </section>
          ))}
        </div>
      </dialog>
    </>
  );
}
