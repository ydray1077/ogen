"use server";
import { redirect } from "next/navigation";
import { call, RecordsError, type Me } from "@/lib/records";
import { clearSession, setSession } from "@/lib/session";

export type LoginState = { error?: string };

export async function login(_: LoginState, form: FormData): Promise<LoginState> {
  let me: Me;
  try {
    me = await call<Me>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email: String(form.get("email") ?? ""), password: String(form.get("password") ?? "") }),
    });
  } catch (e) {
    if (e instanceof RecordsError && e.status === 401) return { error: "אימייל או סיסמה שגויים." };
    return { error: "הכניסה לא הצליחה בגלל תקלה. נסו שוב בעוד רגע." };
  }
  await setSession(me.staff_id);
  redirect("/");
}

export async function logout() {
  await clearSession();
  redirect("/login");
}
