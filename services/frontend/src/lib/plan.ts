// The circular steps of a plan: "must" and "must not" together, in the order the agent ranked them
// (most important first). Plans saved before ranking keep their saved order (musts first).
export function planSteps<T extends { kind: string }>(lines: T[]): T[] {
  return lines.filter((l) => l.kind === "must" || l.kind === "must_not");
}
