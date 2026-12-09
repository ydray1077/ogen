"use client";
import { useEffect, useId, useRef, useState } from "react";

type Props = {
  name: string;
  label: string;
  options: Record<string, string>;
  placeholder?: string;
  defaultValue?: string[];
};

/** A dropdown that keeps several values checked. Submits one hidden input per chosen value. */
export default function MultiSelect({ name, label, options, placeholder = "בחרו…", defaultValue = [] }: Props) {
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<string[]>(defaultValue);
  const box = useRef<HTMLDivElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [open]);

  const toggle = (k: string) => setChosen((c) => (c.includes(k) ? c.filter((x) => x !== k) : [...c, k]));
  // Show in the options' own order, whatever order they were clicked in.
  const ordered = Object.keys(options).filter((k) => chosen.includes(k));

  return (
    <div className="multiselect" ref={box}>
      <span className="ms-label">{label}</span>
      <button type="button" className="ms-trigger" aria-haspopup="listbox" aria-expanded={open} aria-controls={listId}
        onClick={() => setOpen((o) => !o)}>
        {ordered.length ? ordered.map((k) => options[k]).join(", ") : <span className="muted">{placeholder}</span>}
        <span aria-hidden="true" className="ms-caret">▾</span>
      </button>
      {open && (
        <div id={listId} role="listbox" aria-multiselectable="true" className="ms-panel">
          {Object.entries(options).map(([k, v]) => (
            <label key={k}>
              <input type="checkbox" checked={chosen.includes(k)} onChange={() => toggle(k)} />
              {v}
            </label>
          ))}
        </div>
      )}
      {ordered.map((k) => <input key={k} type="hidden" name={name} value={k} />)}
    </div>
  );
}
