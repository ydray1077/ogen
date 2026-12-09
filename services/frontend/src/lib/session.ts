import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { COOKIE, decode, encode } from "./session-token";

const MAX_AGE_S = 8 * 60 * 60;

export async function setSession(staffId: number) {
  (await cookies()).set(COOKIE, encode(staffId), {
    httpOnly: true, sameSite: "lax", secure: process.env.COOKIE_SECURE === "true", path: "/", maxAge: MAX_AGE_S,
  });
}

export async function clearSession() {
  (await cookies()).delete(COOKIE);
}

/** Staff id of the signed-in user, or redirect to /login. */
export async function requireStaff(): Promise<number> {
  const id = decode((await cookies()).get(COOKIE)?.value);
  if (id === null) redirect("/login");
  return id;
}
