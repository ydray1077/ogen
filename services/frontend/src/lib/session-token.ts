import "server-only";
import { createHmac, timingSafeEqual } from "node:crypto";
import { config } from "./config";

export const COOKIE = "ogen_session";
const MAX_AGE_S = 8 * 60 * 60;

function sign(payload: string): string {
  return createHmac("sha256", config.sessionSecret).update(payload).digest("base64url");
}

export function encode(staffId: number, now = Date.now()): string {
  const payload = Buffer.from(JSON.stringify({ staff_id: staffId, exp: now + MAX_AGE_S * 1000 })).toString("base64url");
  return `${payload}.${sign(payload)}`;
}

export function decode(value: string | undefined, now = Date.now()): number | null {
  if (!value) return null;
  const [payload, mac] = value.split(".");
  if (!payload || !mac) return null;
  const want = Buffer.from(sign(payload));
  const got = Buffer.from(mac);
  if (want.length !== got.length || !timingSafeEqual(want, got)) return null;
  try {
    const { staff_id, exp } = JSON.parse(Buffer.from(payload, "base64url").toString());
    return typeof staff_id === "number" && typeof exp === "number" && exp > now ? staff_id : null;
  } catch {
    return null;
  }
}

