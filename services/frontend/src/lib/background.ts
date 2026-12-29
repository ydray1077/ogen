import { errorText } from "./labels.ts";
import type { Background } from "./records.ts";

export const BACKGROUND_MAX = 5000;

/** What is wrong with the text, or null. The server checks the same limit, on the trimmed text. */
export function backgroundProblem(text: string): string | null {
  const over = [...text.trim()].length - BACKGROUND_MAX;
  return over > 0 ? `הטקסט ארוך מדי: צריך לקצר ב־${over.toLocaleString("he-IL")} תווים.` : null;
}

/** The text someone else saved while this one was being written, from the server's refusal. */
export function savedMeanwhile(code: string, details: unknown): Background | null {
  const d = details as Partial<Background> | null | undefined;
  return code === "BACKGROUND_CHANGED" && typeof d?.text === "string" && typeof d.version === "number" ? d as Background : null;
}

export function backgroundErrorText(status: number): string {
  if (status === 404) return "התלמיד לא נמצא. חזרו לרשימת התלמידים.";
  if (status === 409) return "הרקע השתנה בינתיים. העתיקו את מה שכתבתם, רעננו את הדף ונסו שוב.";
  if (status === 422) return "הרקע לא נשמר: אפשר לכתוב עד 5,000 תווים.";
  return errorText(status);
}
