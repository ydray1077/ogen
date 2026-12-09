"use client";
import { useActionState } from "react";
import { closeAlert, type CloseState } from "./actions";

export default function CloseForm({ id }: { id: number }) {
  const [state, action, pending] = useActionState<CloseState, FormData>(closeAlert, {});
  return (
    <form action={action} style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "end" }}>
      <input type="hidden" name="id" value={id} />
      <label style={{ flex: 1, minWidth: 200 }}>הערת סגירה<input id={`note-${id}`} name="note" required /></label>
      <button type="submit" disabled={pending}>סגירת הדגל</button>
      {state.error && <p className="err" role="alert">{state.error}</p>}
    </form>
  );
}
