import { errorText } from "./labels.ts";

/** Hebrew text for an error when adding or editing a treatment step. */
export function stepErrorText(status: number, code: string): string {
  if (code === "FUTURE_DATE") return "תאריך הצעד לא יכול להיות בעתיד";
  if (status === 422) return "הצעד לא נשמר: הטקסט ארוך מ־2,000 תווים או שהתאריך לא תקין.";
  if (code === "STUDENT_NOT_ON_INCIDENT") return "התלמיד כבר לא מופיע בתיעוד הזה. רעננו את הדף.";
  if (code === "STEP_NOT_FOUND") return "הצעד לא נמצא. רעננו את הדף";
  return errorText(status);
}
