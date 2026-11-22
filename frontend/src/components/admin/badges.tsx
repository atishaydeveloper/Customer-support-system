import { Badge } from "@/components/ui/badge";
import type { Action, Severity } from "@/lib/mock-data";
export function SeverityBadge({ s }: { s: Severity }) {
  const v = { low: "muted", medium: "info", high: "warning", critical: "danger" } as const;
  return <Badge variant={v[s]} className="capitalize">{s}</Badge>;
}
export function ActionBadge({ a }: { a: Action }) {
  const v = { ask_followup: "info", proceed: "success", escalate: "danger", exit: "muted" } as const;
  return <Badge variant={v[a]} className="font-mono font-normal">{a}</Badge>;
}
