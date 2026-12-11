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

/** Steps from the school regulations: they only complement the circulars, so they are shown apart. */
export function schoolSteps<T extends { kind: string }>(lines: T[]): T[] {
  return lines.filter((l) => l.kind === "school");
}

export const REGULATION_FORMATS = [".pdf", ".md", ".txt", ".docx", ".png", ".jpg", ".jpeg", ".webp"];
export const MAX_REGULATION_BYTES = 10 * 1024 * 1024;

/** Why a file cannot be uploaded as the school regulations, or null if it can. Checked again by the server. */
export function uploadProblem(name: string, size: number): string | null {
  if (!name || size === 0) return "בחרו קובץ להעלאה.";
  const ext = name.slice(name.lastIndexOf(".")).toLowerCase();
  if (ext === ".doc") return "קובץ DOC ישן אינו נתמך. שמרו אותו ב-Word כ-DOCX והעלו שוב.";
  if (!REGULATION_FORMATS.includes(ext)) return "אפשר להעלות PDF, MD, DOCX או תמונה (PNG, JPG).";
  if (size > MAX_REGULATION_BYTES) return "הקובץ גדול מ-10 MB.";
  return null;
}

/** How the agent reads the regulations, chosen by their length when they were uploaded. */
export function modeLabel(mode: string): string {
  return mode === "full"
    ? "תקנון קצר: הסוכן קורא אותו במלואו בכל תוכנית."
    : "תקנון ארוך: הסוכן מאתר בו בחיפוש את הסעיפים שנוגעים לכל מקרה.";
}
