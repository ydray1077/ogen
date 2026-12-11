// The circular steps of a plan: "must" and "must not" together, in the order the agent ranked them
// (most important first). Plans saved before ranking keep their saved order (musts first).
export function planSteps<T extends { kind: string }>(lines: T[]): T[] {
  return lines.filter((l) => l.kind === "must" || l.kind === "must_not");
}

export type QuotePart = { text: string; mark: boolean };

/** The circular paragraph cut into plain and highlighted parts (the sentences a step is based on). Spans are
 *  clamped to the quote and merged, so a bad span never hides or repeats text. */
export function quoteParts(quote: string, highlights: number[][] | null | undefined): QuotePart[] {
  const spans = (highlights ?? [])
    .map(([a, b]) => [Math.max(0, a), Math.min(quote.length, b)] as [number, number])
    .filter(([a, b]) => a < b)
    .sort((x, y) => x[0] - y[0]);
  const merged: [number, number][] = [];
  for (const s of spans) {
    const last = merged[merged.length - 1];
    if (last && s[0] <= last[1]) last[1] = Math.max(last[1], s[1]);
    else merged.push([...s]);
  }
  const parts: QuotePart[] = [];
  let at = 0;
  for (const [a, b] of merged) {
    if (a > at) parts.push({ text: quote.slice(at, a), mark: false });
    parts.push({ text: quote.slice(a, b), mark: true });
    at = b;
  }
  if (at < quote.length || parts.length === 0) parts.push({ text: quote.slice(at), mark: false });
  return parts;
}

/** "2022-07-31" → "31.7.2022" (the circular is in force from this date). */
export function inForce(iso: string | null | undefined): string {
  const m = iso?.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return m ? `${Number(m[3])}.${Number(m[2])}.${m[1]}` : "";
}
