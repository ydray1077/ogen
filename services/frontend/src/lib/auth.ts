import "server-only";
import { call, type Me } from "./records";
import { requireStaff } from "./session";

export async function currentUser(): Promise<Me> {
  const staffId = await requireStaff();
  return call<Me>("/me", { staffId });
}
