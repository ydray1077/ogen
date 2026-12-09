import { NextResponse, type NextRequest } from "next/server";
import { COOKIE, decode } from "@/lib/session-token";

export function proxy(req: NextRequest) {
  if (decode(req.cookies.get(COOKIE)?.value) === null) {
    return NextResponse.redirect(new URL("/login", req.url));
  }
  return NextResponse.next();
}

export const config = { matcher: ["/((?!login|_next|favicon.ico).*)"] };
