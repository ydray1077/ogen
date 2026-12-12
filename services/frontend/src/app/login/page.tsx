"use client";
import { startTransition, useActionState, type FormEvent } from "react";
import { login, type LoginState } from "./actions";

export default function LoginPage() {
  const [state, action, pending] = useActionState<LoginState, FormData>(login, {});
  // Dispatched here rather than by the form itself, so the email stays in its field after a failed attempt.
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    startTransition(() => action(data));
  };
  return (
    <main className="auth">
      <section className="card auth-card" aria-labelledby="login-title">
        <div className="auth-brand">
          <h1 id="login-title">עוגן</h1>
          <p>ניהול מקרים חריגים בבית הספר</p>
        </div>
        <form action={action} onSubmit={onSubmit}>
          <label>אימייל<input id="email" name="email" type="email" required dir="ltr" autoComplete="username" /></label>
          <label>סיסמה<input id="password" name="password" type="password" required dir="ltr" autoComplete="current-password" /></label>
          {state.error && <p className="banner bad" role="alert">{state.error}</p>}
          <button type="submit" className="auth-submit" disabled={pending} aria-busy={pending || undefined}>
            {pending ? "נכנסים…" : "כניסה"}
          </button>
        </form>
      </section>
      <p className="muted auth-note">זו מערכת הדגמה. כל השמות והאירועים בדויים. אין להזין למערכת פרטים אמיתיים של תלמידים או של צוות.</p>
    </main>
  );
}
