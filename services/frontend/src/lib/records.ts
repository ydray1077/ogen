import "server-only";
import { config } from "./config";

export class RecordsError extends Error {
  constructor(public status: number, public code: string, message: string, public details: Record<string, unknown> = {}) {
    super(message);
  }
}

type Target = { base: string; token: string; timeoutMs: number; name: string };
const RECORDS: Target = { base: config.recordsUrl, token: config.recordsToken, timeoutMs: config.timeoutMs, name: "RECORDS" };
const AGENT: Target = { base: config.agentUrl, token: config.agentToken, timeoutMs: config.planTimeoutMs, name: "AGENT" };

export function call<T>(path: string, init: RequestInit & { staffId?: number; timeoutMs?: number } = {}): Promise<T> {
  return request<T>(init.timeoutMs ? { ...RECORDS, timeoutMs: init.timeoutMs } : RECORDS, path, init);
}

export function callAgent<T>(path: string, init: RequestInit & { staffId?: number } = {}): Promise<T> {
  return request<T>(AGENT, path, init);
}

async function request<T>(t: Target, path: string, init: RequestInit & { staffId?: number; timeoutMs?: number }): Promise<T> {
  const headers: Record<string, string> = { "X-Service-Token": t.token, "Content-Type": "application/json" };
  if (init.staffId !== undefined) headers["X-Staff-Id"] = String(init.staffId);
  let res: Response;
  try {
    res = await fetch(`${t.base}${path}`, {
      ...init, headers, cache: "no-store", signal: AbortSignal.timeout(t.timeoutMs),
    });
  } catch {
    throw new RecordsError(503, `${t.name}_UNAVAILABLE`, `${t.name.toLowerCase()} did not answer`);
  }
  if (res.status === 204) return null as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const e = body?.error ?? {};
    throw new RecordsError(res.status, e.code ?? "HTTP_ERROR", e.message ?? res.statusText, e.details ?? {});
  }
  return body as T;
}

export type Me = { staff_id: number; name: string; role: string; permissions: string[] };
export type Student = {
  id: number; name: string; class_name: string; gender: "male" | "female" | "other"; level: number | null; level_since?: string | null;
};
export type Step = { id: number; text: string; taken_on: string; author_id: number; author_name: string; updated_at: string | null };
export type Participant = { student_id: number; name: string; role: string | null };
export type FileIncident = {
  id: number; kind: "incident" | "session"; from_session?: boolean; version: number; occurred_at: string; types: string[]; description: string; red_flag: boolean; my_role: string | null;
  steps?: Step[]; participants?: Participant[];
};
export type Why = { dimension: string; text: string };
export type AssessmentSummary = {
  id: number; incident_id: number; status: string; level: number | null; escalate: boolean | null; why: Why[] | null;
  created_at: string; final_level: number | null; review_reason: string | null;
};
export type Background = { text: string; version: number; updated_at: string; updated_by_name: string };
export type StudentFile = {
  background?: Background | null;
  student: Student & { level_since?: string | null }; incidents: FileIncident[]; assessments: AssessmentSummary[];
};
export type Dimension = { score: number; quotes?: string[]; unsupported?: boolean; source?: string };
export type QueueItem = {
  id: number; status: "pending_review" | "failed"; student_id: number; student_name: string; class_name: string;
  kind: "incident" | "session"; incident_id: number; level: number | null; escalate: boolean | null; why: Why[] | null;
  dimensions: Record<string, Dimension> | null; patterns: Record<string, unknown> | null;
  created_at: string;
};
export type Alert = {
  id: number; kind: string; student_id: number | null; incident_id: number | null; reason: string;
  status: string; note: string | null; created_at: string; read_at: string | null;
  /** Escalations: the level they were raised at (4 is urgent). */
  level?: number | null;
  /** The students the alert is about: its student, or everyone in the record a red flag was raised on. */
  students?: { id: number; name: string; class_name: string }[];
};
export type IncidentOut = {
  id: number; version: number; red_flag: boolean; students: { id: number; name: string }[];
  /** "incident" also for a session saved as an incident because of a dangerous phrase (then from_session). */
  kind?: "incident" | "session"; from_session?: boolean;
};

export type PlanLine = {
  kind: "must" | "must_not" | "recommended" | "draft" | "school"; text: string; chunk_id: number; circular_number: string;
  circular_title: string; section: string; section_title: string; quote: string;
  entry?: { date: string; kind: "incident" | "session"; types: string[] } | null;
  hat?: "authoritative" | "responsible" | "therapeutic" | null;
  /** When the step is due. Plans built before steps were timed have none. */
  when?: "now" | "today" | "days" | "later" | null;
  collection?: "circulars" | "psychology" | "regulations"; publisher?: string;
  effective_date?: string | null; highlights?: number[][];
};
export type Recommendation = {
  text: string; hats: string[];
  sources: Pick<PlanLine, "chunk_id" | "quote" | "circular_number" | "circular_title" | "section" | "section_title" | "collection" | "publisher" | "highlights">[];
};
export type Plan = {
  id: number; version: number; lines: PlanLine[]; recommendation?: Recommendation | null; removed_lines: number; not_found_types: string[];
  school_conflicts?: SchoolConflict[];
  created_at: string; model: string;
};

export type ConflictSide = {
  chunk_id: number; quote: string; section: string; section_title: string; circular_number?: string; circular_title?: string;
  effective_date?: string | null; highlights?: number[][];
};
/** The school regulations say something a circular contradicts; the plan followed the circular. */
export type SchoolConflict = { note: string; school: ConflictSide; circular: ConflictSide };
export type Regulations = { filename: string; uploaded_at: string; chars: number; mode: "full" | "search"; text: string };
