"use server";
import { revalidatePath } from "next/cache";
import { errorText } from "@/lib/labels";
import { TOO_LARGE_TEXT, UNSUPPORTED_TEXT, uploadProblem } from "@/lib/plan";
import { call, RecordsError } from "@/lib/records";
import { requireStaff } from "@/lib/session";

export type SchoolState = { error?: string; ok?: string };

const UPLOAD_TIMEOUT_MS = 175_000; // a scanned file is read page by page by the model

function message(e: unknown): string {
  if (!(e instanceof RecordsError)) return errorText(500);
  switch (e.code) {
    case "DOC_NOT_SUPPORTED": return "קובץ DOC ישן אינו נתמך. שמרו אותו ב-Word כ-DOCX והעלו שוב.";
    case "UNSUPPORTED_FORMAT": return UNSUPPORTED_TEXT;
    case "FILE_TOO_LARGE": return TOO_LARGE_TEXT;
    case "TOO_MANY_PAGES": return "הקובץ ארוך מדי: אפשר עד 60 עמודים.";
    case "TOO_MANY_SCANNED_PAGES": return "יש בקובץ יותר מ-15 עמודים סרוקים. העלו קובץ עם טקסט (למשל DOCX או PDF שנשמר מ-Word).";
    case "TEXT_TOO_LONG": return "התקנון ארוך מדי. העלו רק את הפרקים הרלוונטיים.";
    case "NO_TEXT": return "לא נמצא טקסט קריא בקובץ. נסו קובץ ברור יותר.";
    case "BAD_FILE": return "לא הצלחנו לקרוא את הקובץ. ודאו שהוא תקין ושהסיומת מתאימה לסוג הקובץ.";
    case "NO_REGULATIONS": return "אין תקנון להסרה.";
    case "READER_UNAVAILABLE": case "EMBEDDINGS_UNAVAILABLE": case "KNOWLEDGE_UNAVAILABLE":
      return "שירות קריאת התקנון אינו זמין כרגע. נסו שוב בעוד כמה דקות.";
  }
  return errorText(e.status);
}

export async function uploadRegulations(_: SchoolState, form: FormData): Promise<SchoolState> {
  const staffId = await requireStaff();
  const file = form.get("file");
  if (!(file instanceof File)) return { error: "בחרו קובץ להעלאה." };
  const problem = uploadProblem(file.name, file.size);
  if (problem) return { error: problem };
  const content_b64 = Buffer.from(await file.arrayBuffer()).toString("base64");
  try {
    await call("/school/regulations", {
      method: "PUT", staffId, timeoutMs: UPLOAD_TIMEOUT_MS, body: JSON.stringify({ filename: file.name, content_b64 }),
    });
  } catch (e) {
    return { error: message(e) };
  }
  revalidatePath("/school");
  return { ok: "התקנון נשמר. מעכשיו התוכניות החדשות יתחשבו בו. תוכניות קיימות לא משתנות; לעדכון, בנו אותן מחדש בתיק התלמיד." };
}

export async function removeRegulations(): Promise<SchoolState> {
  const staffId = await requireStaff();
  try {
    await call("/school/regulations", { method: "DELETE", staffId });
  } catch (e) {
    return { error: message(e) };
  }
  revalidatePath("/school");
  return { ok: "התקנון הוסר. התוכניות החדשות ייבנו לפי חוזרי המנכ״ל בלבד." };
}
