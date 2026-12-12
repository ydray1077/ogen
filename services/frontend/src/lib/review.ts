// The review queue page. Pure, so it is tested without a server.
import { sortQueue } from "./home.ts";
import type { QueueItem } from "./records.ts";

export { sortQueue };

/** The queue to show: the server's items, plus the ones this page has just sent a decision for. Those are gone from
 *  the server's queue after saving, but their card stays (with the success message) until the next page load.
 *  Always in queue order: escalations, then the system's level high to low, then oldest; failed ones last. */
export function withKept(items: QueueItem[], kept: QueueItem[]): QueueItem[] {
  const ids = new Set(items.map((i) => i.id));
  return sortQueue([...items, ...kept.filter((k) => !ids.has(k.id))]);
}
