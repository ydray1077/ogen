"use client";
import { useEffect, useId, useRef, useState } from "react";

type Props = {
  name: string;
  label: string;
  options: Record<string, string>;
  /** The button text while nothing is chosen. A name for the action ("בחירת סוגים"), not an instruction. */
  placeholder?: string;
  /** A help line under the label, read with the button. */
  help?: string;
  defaultValue?: string[];
  onChange?: (chosen: string[]) => void;
  /** Error text shown under the field (the field is marked invalid). */
  error?: string;
};

/** A dropdown that keeps several values checked. Submits one hidden input per chosen value. */
export default function MultiSelect({ name, label, options, placeholder = "בחירה…", help, defaultValue = [], onChange, error }: Props) {
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<string[]>(defaultValue);
  const box = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const id = useId();

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); trigger.current?.focus(); } };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [open]);

  const toggle = (k: string) => {
    const next = chosen.includes(k) ? chosen.filter((x) => x !== k) : [...chosen, k];
    setChosen(next);
    onChange?.(next);
  };
  // Show in the options' own order, whatever order they were clicked in.
  const ordered = Object.keys(options).filter((k) => chosen.includes(k));
  const describedBy = [help && `${id}-help`, error && `${id}-error`].filter(Boolean).join(" ") || undefined;

  return (
    <div className="multiselect" ref={box}>
      <span className="ms-label" id={`${id}-label`}>{label}</span>
      {help && <span className="field-help" id={`${id}-help`}>{help}</span>}
      <button type="button" ref={trigger} id={`${id}-button`} className={error ? "ms-trigger is-invalid" : "ms-trigger"} aria-expanded={open} aria-controls={open ? `${id}-panel` : undefined}
        aria-labelledby={`${id}-label ${id}-button`} aria-describedby={describedBy}
        onClick={() => setOpen((o) => !o)}>
        {ordered.length ? ordered.map((k) => options[k]).join(", ") : <span className="muted">{placeholder}</span>}
        <span aria-hidden="true" className="ms-caret">▾</span>
      </button>
      {open && (
        <div id={`${id}-panel`} role="group" aria-labelledby={`${id}-label`} className="ms-panel">
          {Object.entries(options).map(([k, v]) => (
            <label key={k}>
              <input type="checkbox" checked={chosen.includes(k)} onChange={() => toggle(k)} />
              {v}
            </label>
          ))}
        </div>
      )}
      {error && <p className="field-error" id={`${id}-error`}>{error}</p>}
      {ordered.map((k) => <input key={k} type="hidden" name={name} value={k} />)}
    </div>
  );
}
