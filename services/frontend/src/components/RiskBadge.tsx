import { levelLabel } from "@/lib/labels";

/** The risk level as a badge: always with its text, never color alone. Level 4 is filled and carries "!". */
export default function RiskBadge({ level, large = false }: { level: number | null; large?: boolean }) {
  return (
    <span className={large ? "badge-risk large" : "badge-risk"} data-level={level ?? 0}>
      {large && <span>רמת סיכון:</span>}
      {levelLabel(level)}
    </span>
  );
}
