"use client";
import { useActionState } from "react";
import { login, type LoginState } from "./actions";

export default function LoginPage() {
  const [state, action, pending] = useActionState<LoginState, FormData>(login, {});
  return (
    <main>
      <h1>כניסה לעוגן</h1>
      <form action={action} className="card">
        <label>אימייל<input id="email" name="email" type="email" required dir="ltr" autoComplete="username" /></label>
        <label>סיסמה<input id="password" name="password" type="password" required dir="ltr" autoComplete="current-password" /></label>
        {state.error && <p className="err" role="alert">{state.error}</p>}
        <button type="submit" disabled={pending}>{pending ? "נכנס…" : "כניסה"}</button>
      </form>
      <p className="muted">נתוני הדגמה בלבד. כל השמות במערכת בדויים.</p>
    </main>
  );
}
