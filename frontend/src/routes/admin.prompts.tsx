import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/admin/PageHeader";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { agentPrompts, fillPrompt } from "@/lib/mock-data";
import { useCompany } from "@/lib/company-context";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/admin/prompts")({
  head: () => ({ meta: [
    { title: "Agent prompts — Relay" },
    { name: "description", content: "Review Relay agent prompt templates and company-specific previews." },
    { property: "og:title", content: "Agent prompts — Relay" },
    { property: "og:description", content: "Review Relay agent prompt templates and company-specific previews." },
    { property: "og:type", content: "website" },
    { name: "twitter:card", content: "summary" },
  ] }),
  component: Prompts,
});

const vars = ["{{company_name}}", "{{company_domain}}", "{{support_email}}"];

function Prompts() {
  const { active } = useCompany();
  const [prompts, setPrompts] = useState(agentPrompts);
  const [selId, setSelId] = useState(agentPrompts[0]!.id);
  const sel = prompts.find((p) => p.id === selId)!;
  const update = (template: string) => setPrompts((ps) => ps.map((p) => (p.id === selId ? { ...p, template } : p)));

  return (
    <>
      <PageHeader eyebrow="Workflow" title="Agent prompts">
        <Button onClick={() => toast.success("Prompts saved")}>Save changes</Button>
      </PageHeader>
      <p className="-mt-4 mb-6 max-w-2xl text-sm text-muted-foreground">
        Prompts use placeholders instead of a hard-coded company name, so switching companies only means changing the details on the Company page.
      </p>
      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <ol className="space-y-1">
          {prompts.map((p, i) => (
            <li key={p.id}>
              <button onClick={() => setSelId(p.id)} className={cn("flex w-full gap-3 rounded-lg px-3 py-2.5 text-left transition", selId === p.id ? "bg-card shadow-soft" : "hover:bg-card/60")}>
                <span className="font-mono text-xs text-muted-foreground">{String(i + 1).padStart(2, "0")}</span>
                <span><span className="block text-sm font-medium">{p.name}</span><span className="block text-xs text-muted-foreground">{p.role}</span></span>
              </button>
            </li>
          ))}
        </ol>
        <div className="grid gap-4 xl:grid-cols-2">
          <div className="rounded-xl border bg-card p-5 shadow-soft">
            <p className="eyebrow mb-3">Template</p>
            <Textarea value={sel.template} onChange={(e) => update(e.target.value)} rows={12} className="font-mono text-sm" />
            <div className="mt-3 flex flex-wrap gap-2">
              {vars.map((v) => (
                <button key={v} onClick={() => update(sel.template + " " + v)} className="rounded-md border bg-muted px-2 py-1 font-mono text-xs hover:border-primary">{v}</button>
              ))}
            </div>
          </div>
          <div className="rounded-xl border bg-ink p-5 text-ink-foreground">
            <p className="eyebrow mb-3 !text-ink-foreground/60">Preview · {active.name}</p>
            <pre className="whitespace-pre-wrap font-mono text-sm leading-relaxed">{fillPrompt(sel.template, active)}</pre>
          </div>
        </div>
      </div>
    </>
  );
}
