"use client";
import Link from "next/link";
import { startTransition, useActionState, useRef, useState, type FormEvent, type RefObject } from "react";
import { studentProblems, type StudentProblems } from "@/lib/students";
import { addStudent, type AddState } from "./actions";

type Props = { dialog: RefObject<HTMLDialogElement | null>; classes: string[]; className: string | null };

/** The pop-up that adds students. It stays open after a save, with the class kept, so a whole class goes in quickly. */
export default function AddStudent({ dialog, classes, className }: Props) {
  const [name, setName] = useState("");
  const [cls, setCls] = useState(className ?? "");
  const [problems, setProblems] = useState<StudentProblems>({});
  const nameInput = useRef<HTMLInputElement>(null);
  const classInput = useRef<HTMLInputElement>(null);
  const [state, action, pending] = useActionState<AddState, FormData>(async (prev, form) => {
    const next = await addStudent(prev, form);
    setProblems(next.problems ?? {});
    if (next.added) { setName(""); setCls(next.added.className); }
    nameInput.current?.focus();
    return next;
  }, {});
  const [dirty, setDirty] = useState(false);   // typing again: the last save's message no longer applies
  const said = dirty ? {} : state;

  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();   // not a form action: React would empty the fields, also after a failed save
    if (pending) return;
    const p = studentProblems(name, cls);
    setProblems(p);
    setDirty(false);
    if (p.name || p.className) {
      setDirty(true);
      (p.name ? nameInput : classInput).current?.focus();
      return;
    }
    const form = new FormData(e.currentTarget);
    startTransition(() => action(form));
  };

  return (
    <dialog ref={dialog} className="source-dialog add-student" aria-labelledby="add-student-title">
      <header className="dialog-header">
        <h2 className="dialog-title" id="add-student-title">הוספת תלמיד</h2>
        <button type="button" className="quiet dialog-close-top" onClick={() => dialog.current?.close()}>
          <span aria-hidden="true">✕</span> סגירה
        </button>
      </header>
      <form className="source-body" onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor="student-name">שם מלא</label>
          <input id="student-name" name="name" ref={nameInput} value={name} autoFocus autoComplete="off"
            onChange={(e) => { setName(e.target.value); setDirty(true); setProblems((p) => ({ ...p, name: undefined })); }}
            aria-invalid={problems.name ? true : undefined} aria-describedby={problems.name ? "student-name-error" : undefined} />
          {problems.name && <p className="field-error" id="student-name-error" role="alert">{problems.name}</p>}
        </div>
        <div className="field">
          <label htmlFor="student-class">כיתה</label>
          <input id="student-class" name="class_name" ref={classInput} value={cls} list="student-classes" autoComplete="off"
            placeholder="למשל: ז1"
            onChange={(e) => { setCls(e.target.value); setDirty(true); setProblems((p) => ({ ...p, className: undefined })); }}
            aria-invalid={problems.className ? true : undefined}
            aria-describedby={problems.className ? "student-class-error" : undefined} />
          <datalist id="student-classes">{classes.map((c) => <option key={c} value={c} />)}</datalist>
          {problems.className && <p className="field-error" id="student-class-error" role="alert">{problems.className}</p>}
        </div>
        <button type="submit" className="large" disabled={pending} aria-busy={pending || undefined}>
          {pending ? "שומרים…" : "שמירה"}
        </button>
        {said.error && <p className="banner bad" role="alert">{said.error}</p>}
        {said.existing && (
          <p className="banner bad" role="alert">
            השם {said.existing.name} כבר רשום בכיתה {said.existing.className}. <Link href={`/students/${said.existing.id}`}>לתיק הקיים</Link>
          </p>
        )}
        {said.added && (
          <p className="banner ok" role="status">
            נשמר: {said.added.name}, כיתה {said.added.className}. אפשר להוסיף עוד, או <Link href={`/students/${said.added.id}`}>לעבור לתיק</Link>
          </p>
        )}
      </form>
    </dialog>
  );
}
