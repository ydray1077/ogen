// The circular steps of a plan: "must" and "must not" together, in the order the agent ranked them
// (most important first). Plans saved before ranking keep their saved order (musts first).
export function planSteps<T extends { kind: string }>(lines: T[]): T[] {
  return lines.filter((l) => l.kind === "must" || l.kind === "must_not");
}

const WHEN: Record<string, string> = { now: "מיד", today: "עוד היום", days: "בימים הקרובים", later: "בשבועות הבאים" };

export type StepGroup<T> = { title: string | null; start: number; steps: T[] };

/** The steps under the time each is due, numbered on from group to group. The order is the agent's; an older plan,
 *  whose steps have no time, is one group with no title. */
export function stepGroups<T extends { when?: string | null }>(steps: T[]): StepGroup<T>[] {
  const groups: StepGroup<T>[] = [];
  steps.forEach((step, i) => {
    const title = WHEN[step.when ?? ""] ?? null;
    const last = groups[groups.length - 1];
    if (last && last.title === title) last.steps.push(step);
    else groups.push({ title, start: i + 1, steps: [step] });
  });
  return groups;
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

/** The line in the recommendation's sources dialog when none of its passages has a marked sentence (as the step
 *  dialog says for one passage). Null when at least one passage has a mark. */
export function unmarkedSourcesNote(sources: { quote: string; highlights?: number[][] | null }[]): string | null {
  if (sources.some((s) => quoteParts(s.quote, s.highlights).some((p) => p.mark))) return null;
  return sources.length === 1
    ? "בקטע הזה לא סומנו משפטים מסוימים. ההמלצה נשענת על הקטע כולו."
    : "בקטעים האלה לא סומנו משפטים מסוימים. ההמלצה נשענת על הקטעים כולם.";
}

/** Display-only cleanup of text extracted from PDFs: a run of spaces or tabs becomes one space, spaces next to a
 *  line break go, and more than one blank line becomes one. */
export function tidyText(text: string): string {
  return text
    .replace(/\r\n?/g, "\n")
    .replace(/[ \t\f\v ]+/g, " ")
    .replace(/ ?\n ?/g, "\n")
    .replace(/\n{3,}/g, "\n\n");
}

/** tidyText on each part AFTER quoteParts split the raw quote, so the highlight offsets (which count the raw text)
 *  stay correct. The same rules hold across part boundaries, and the quote's leading and trailing blanks go. */
export function tidyParts(parts: QuotePart[]): QuotePart[] {
  const out: QuotePart[] = [];
  let tail = "";
  for (const p of parts) {
    let text = tidyText(p.text);
    if (out.length === 0) text = text.replace(/^\s+/, "");
    if (/[ \n]$/.test(tail)) text = text.replace(/^ +/, "");
    const endBreaks = /\n*$/.exec(tail)![0].length;
    if (endBreaks > 0) text = text.replace(/^\n+/, (m) => "\n".repeat(Math.max(0, Math.min(m.length, 2 - endBreaks))));
    if (!text) continue;
    out.push({ text, mark: p.mark });
    tail = (tail + text).slice(-3);
  }
  const last = out[out.length - 1];
  if (last) {
    last.text = last.text.replace(/\s+$/, "");
    if (!last.text) out.pop();
  }
  return out.length ? out : [{ text: "", mark: false }];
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

export const UNSUPPORTED_TEXT = "אפשר להעלות קובץ PDF, \u200fDOCX, \u200fMD או תמונה (PNG, \u200fJPG).";
export const TOO_LARGE_TEXT = "הקובץ גדול מ־10 מ״ב.";

/** Why a file cannot be uploaded as the school regulations, or null if it can. Checked again by the server. */
export function uploadProblem(name: string, size: number): string | null {
  if (!name || size === 0) return "בחרו קובץ להעלאה.";
  const ext = name.slice(name.lastIndexOf(".")).toLowerCase();
  if (ext === ".doc") return "קובץ DOC ישן אינו נתמך. שמרו אותו ב-Word כ-DOCX והעלו שוב.";
  if (!REGULATION_FORMATS.includes(ext)) return UNSUPPORTED_TEXT;
  if (size > MAX_REGULATION_BYTES) return TOO_LARGE_TEXT;
  return null;
}

/** The line under the current regulations: plans are built once and never rebuilt by themselves, so the ones
 *  built before the upload (date and time, as shown above it) do not include it. */
export const oldPlansNote = (uploaded: string) =>
  `תוכניות שנבנו לפני ${uploaded} אינן כוללות את התקנון. כדי לכלול אותו, בנו תוכנית מעודכנת בתיק התלמיד.`;

/** The reason next to the disabled upload button while no file is chosen. */
export const chooseFirstText = (replacing: boolean) => (replacing ? "בחרו קובץ כדי להחליף." : "בחרו קובץ כדי להעלות.");

/** A file name inside plain text (a confirm dialog), isolated and laid out left to right as in a file manager:
 *  the name, then ".pdf" right after it, instead of "pdf." on the far side ("pdf.תקנון"). In the page itself a
 *  <bdi dir="ltr"> (the FileName component) does the same. */
export const isolateName = (name: string) => `⁦${name}⁩`;

/** How the system reads the regulations, chosen by their length when they were uploaded. */
export function modeLabel(mode: string): string {
  return mode === "full"
    ? "התקנון קצר, ולכן המערכת קוראת את כולו בכל בניית תוכנית."
    : "התקנון ארוך, ולכן בכל בניית תוכנית המערכת מחפשת בו רק את הסעיפים שנוגעים למקרה.";
}

/** One position on the recommendation dial: the general recommendation at 12 o'clock, then each tone. */
export type DialOption<S> = { key: string; label: string; angle: number; text: string | null; sources: S[] };

const DIAL: { key: string; label: string; angle: number }[] = [
  { key: "general", label: "כללית", angle: 0 },
  { key: "authoritative", label: "סמכותית", angle: 90 },
  { key: "responsible", label: "אחראית", angle: 180 },
  { key: "therapeutic", label: "טיפולית", angle: 270 },
];

type DialLine = { kind: string; hat?: string | null; text: string };

/** The dial's four positions from a saved plan. A tone with no draft has text null (shown greyed out). */
export function dialOptions<S, L extends DialLine>(plan: { recommendation?: { text: string; sources: S[] } | null; lines: L[] },
  toSource: (line: L) => S = (l) => l as unknown as S): DialOption<S>[] {
  return DIAL.map((d) => {
    if (d.key === "general") return { ...d, text: plan.recommendation?.text ?? null, sources: plan.recommendation?.sources ?? [] };
    const draft = plan.lines.find((l) => l.kind === "draft" && l.hat === d.key);
    return { ...d, text: draft?.text ?? null, sources: draft ? [toSource(draft)] : [] };
  });
}

/** The position a drag ends on: the nearest one (by angle, around the circle) that has a recommendation. */
export function nearestOption(options: { key: string; angle: number; text: string | null }[], angle: number): string {
  const gap = (a: number) => { const d = Math.abs(((a - angle) % 360 + 360) % 360); return Math.min(d, 360 - d); };
  return options.filter((o) => o.text !== null).sort((a, b) => gap(a.angle) - gap(b.angle))[0]?.key ?? "general";
}
