"use client";
import { useRef } from "react";
import type { Recommendation } from "@/lib/records";

/** All the sources behind the recommendation, in one dialog, on demand. */
export default function SourcesButton({ sources }: { sources: Recommendation["sources"] }) {
  const dialog = useRef<HTMLDialogElement>(null);
  if (sources.length === 0) return null;
  return (
    <>
      <button type="button" className="secondary small" onClick={() => dialog.current?.showModal()}>
        מקורות ({sources.length})
      </button>
      <dialog ref={dialog} className="source-dialog" aria-label="מקורות ההמלצה"
        onClick={(e) => { if (e.target === dialog.current) dialog.current?.close(); }}>
        <div className="source-body">
          {sources.map((s) => (
            <section key={s.chunk_id} style={{ display: "grid", gap: 6 }}>
              <header>
                <strong>{s.collection === "psychology" ? s.circular_title
                  : s.collection === "regulations" ? "תקנון בית הספר" : <>חוזר מנכ&quot;ל {s.circular_number}</>}</strong>
                <div className="muted">{s.collection === "psychology" ? `${s.publisher} · ${s.section}`
                  : s.collection === "regulations" ? `סעיף ${s.section}${s.section_title ? ` · ${s.section_title}` : ""}`
                  : `${s.circular_title} · ${s.section ? `סעיף ${s.section} · ` : ""}${s.section_title}`}</div>
              </header>
              <blockquote className="quote"><p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{s.quote}</p></blockquote>
            </section>
          ))}
          <form method="dialog"><button type="submit">סגירה</button></form>
        </div>
      </dialog>
    </>
  );
}
