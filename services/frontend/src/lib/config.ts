import "server-only";

function need(name: string, min = 1): string {
  const v = process.env[name];
  if (!v || v.length < min) throw new Error(`Missing or too short setting: ${name}`);
  return v;
}

export const config = {
  recordsUrl: need("RECORDS_URL"),
  recordsToken: need("RECORDS_SERVICE_TOKEN", 8),
  sessionSecret: need("SESSION_SECRET", 32),
  timeoutMs: 5000,
  agentUrl: need("AGENT_URL"),
  agentToken: need("AGENT_SERVICE_TOKEN", 8),
  planTimeoutMs: 170000,
};
