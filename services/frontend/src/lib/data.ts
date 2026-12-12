import "server-only";
import { cache } from "react";
import { call, type Alert, type QueueItem } from "./records";

// The lists behind the app bar counters and the home page cards. Cached per request, so a page that shows
// both makes one call each. Callers check the permission first and handle failure themselves.

export const reviewQueue = cache((staffId: number) => call<QueueItem[]>("/review/queue", { staffId }));

export const openAlerts = cache((staffId: number) => call<Alert[]>("/alerts?status=open", { staffId }));

export type Loaded<T> = { ok: true; data: T } | { ok: false };

/** One data call that may fail on its own without taking the page down. */
export async function attempt<T>(load: () => Promise<T>): Promise<Loaded<T>> {
  try {
    return { ok: true, data: await load() };
  } catch {
    return { ok: false };
  }
}
