import "server-only";
import { config } from "./config";

export class RecordsError extends Error {
  constructor(public status: number, public code: string, message: string, public details: Record<string, unknown> = {}) {
    super(message);
  }
}

export async function call<T>(path: string, init: RequestInit & { staffId?: number } = {}): Promise<T> {
  const headers: Record<string, string> = { "X-Service-Token": config.recordsToken, "Content-Type": "application/json" };
  if (init.staffId !== undefined) headers["X-Staff-Id"] = String(init.staffId);
  let res: Response;
  try {
    res = await fetch(`${config.recordsUrl}${path}`, {
      ...init, headers, cache: "no-store", signal: AbortSignal.timeout(config.timeoutMs),
    });
  } catch {
    throw new RecordsError(503, "RECORDS_UNAVAILABLE", "records did not answer");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const e = body?.error ?? {};
    throw new RecordsError(res.status, e.code ?? "HTTP_ERROR", e.message ?? res.statusText, e.details ?? {});
  }
  return body as T;
}

export type Me = { staff_id: number; name: string; role: string; permissions: string[] };
export type Student = { id: number; name: string; class_name: string; level: number | null };
export type FileIncident = {
  id: number; version: number; occurred_at: string; types: string[]; description: string; red_flag: boolean; my_role: string | null;
};
export type StudentFile = { student: Student; incidents: FileIncident[] };
export type Alert = {
  id: number; kind: string; student_id: number | null; incident_id: number | null; reason: string;
  status: string; note: string | null; created_at: string; read_at: string | null;
};
export type IncidentOut = {
  id: number; version: number; red_flag: boolean; students: { id: number; name: string }[];
};
