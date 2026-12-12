"use client";
import { useState } from "react";
import type { Rule } from "@/lib/labels";
import RuleForm from "./RuleForm";
import RuleList from "./RuleList";

export type ShownRule = Rule & { text: string };

/** The form and the list side by side. Only the result of the latest action shows: adding hides the list's
 *  "הכלל נמחק", deleting hides the form's "הכלל נוסף". */
export default function RulesPanel({ rules }: { rules: ShownRule[] }) {
  const [last, setLast] = useState<"add" | "delete" | null>(null);
  return (
    <div className="grid-2 rules-grid">
      <RuleForm rules={rules} showResult={last !== "delete"} onSent={() => setLast("add")} />
      <RuleList rules={rules} showResult={last !== "add"} onSent={() => setLast("delete")} />
    </div>
  );
}
