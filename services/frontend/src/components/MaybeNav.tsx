import { currentUser } from "@/lib/auth";
import type { Me } from "@/lib/records";
import BrandBar from "./BrandBar";
import Nav from "./Nav";

/** The app bar on pages that must render even when the user cannot be loaded (not-found pages). */
export default async function MaybeNav() {
  let me: Me | null = null;
  try {
    me = await currentUser();
  } catch {
    me = null;
  }
  return me ? <Nav me={me} /> : <BrandBar />;
}

