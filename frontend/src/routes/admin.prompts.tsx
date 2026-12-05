import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/admin/PageHeader";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { agentPrompts as mockPrompts, fillPrompt } from "@/lib/mock-data";
import { useCompany } from "@/lib/company-context";
import { cn } from "@/lib/utils";
import { fetchCompanyPrompts, updateCompanyPrompt } from "@/lib/admin-api";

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
const ORDER = ["intent", "image", "reasoner", "followup", "query", "curator", "builder", "handlers"];

function buildCombinedPreview(template: string, basePrompt: string | undefined, active: { id: string; name: string; domain: string; supportEmail: string; tagline: string; greeting: string; index: string }, promptId: string) {
  const renderedGuidance = fillPrompt(template, active).trim();
  const core = (basePrompt || "").trim();
  if (!core) return renderedGuidance;
  if (!renderedGuidance) return core;
  if (promptId === "image") {
    return `Company-Specific Visual Guidance:\n${renderedGuidance}\n\n${core}`;
  }
  return `### Company-Specific Guidelines & Persona\n${renderedGuidance}\n\n### Core Workflow Rules\n${core}`;
}

function Prompts() {
  const { active } = useCompany();
  const [prompts, setPrompts] = useState(mockPrompts);
  const [selId, setSelId] = useState(mockPrompts[0]!.id);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [previewMode, setPreviewMode] = useState<"combined" | "base">("combined");

  useEffect(() => {
    let ignore = false;
    setLoading(true);
    void fetchCompanyPrompts(active.id)
      .then((res) => {
        if (!ignore && res && res.length > 0) {
          const sorted = [...res].sort((a, b) => {
            const ia = ORDER.indexOf(a.id);
            const ib = ORDER.indexOf(b.id);
            return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
          });
          setPrompts(sorted);
          setSelId((prev) => (sorted.some((p) => p.id === prev) ? prev : sorted[0]!.id));
        }
      })
      .catch((err) => {
        console.error("fetchCompanyPrompts failed:", err);
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => { ignore = true; };
  }, [active.id]);

  const sel = prompts.find((p) => p.id === selId) ?? prompts[0] ?? mockPrompts[0]!;
  const update = (template: string) => setPrompts((ps) => ps.map((p) => (p.id === selId ? { ...p, template } : p)));

  const handleSave = async () => {
    setSaving(true);
    try {
      const res = await updateCompanyPrompt(active.id, sel.id, sel.template);
      if (res) {
        setPrompts((ps) => ps.map((p) => (p.id === res.id ? { ...p, ...res } : p)));
        toast.success(`Guidelines for "${sel.name}" saved`);
      } else {
        toast.success("Prompt saved");
      }
    } catch {
      toast.error("Failed to save prompt");
    } finally {
      setSaving(false);
    }
  };

  const previewText =
    previewMode === "base"
      ? (sel.basePrompt || "Core backend prompt unavailable (connect backend API to inspect).")
      : buildCombinedPreview(sel.template, sel.basePrompt, active, sel.id);

  return (
    <>
      <PageHeader eyebrow="Workflow" title="Agent prompts">
        <Button onClick={handleSave} disabled={saving}>{saving ? "Saving…" : "Save changes"}</Button>
      </PageHeader>
      <p className="-mt-4 mb-6 max-w-3xl text-sm text-muted-foreground">
        Edit company-specific guidelines and brand placeholders on the left, while inspecting the full core backend prompt (loaded from <code className="font-mono text-xs">workflow.py</code>, <code className="font-mono text-xs">llm.py</code>, and <code className="font-mono text-xs">prompts/*.txt</code>) on the right. Schema constraints remain protected in code.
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
            <div className="mb-3 flex items-center justify-between">
              <p className="eyebrow">Company Guidelines (Editable)</p>
              {loading && <span className="text-xs text-muted-foreground">Syncing…</span>}
            </div>
            <Textarea
              value={sel.template}
              onChange={(e) => update(e.target.value)}
              rows={14}
              placeholder="Add company-specific tone, branding, or policy guidance here..."
              className="font-mono text-sm"
            />
            <div className="mt-3 flex flex-wrap gap-2">
              {vars.map((v) => (
                <button key={v} onClick={() => update(sel.template + (sel.template.endsWith(" ") || !sel.template ? "" : " ") + v)} className="rounded-md border bg-muted px-2 py-1 font-mono text-xs hover:border-primary">{v}</button>
              ))}
            </div>
          </div>
          <div className="flex flex-col rounded-xl border bg-ink p-5 text-ink-foreground">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <p className="eyebrow !text-ink-foreground/60">
                {previewMode === "combined" ? `Runtime Preview · ${active.name}` : "Core Backend Prompt (Read-Only)"}
              </p>
              <div className="flex rounded-md border border-white/15 bg-black/20 p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setPreviewMode("combined")}
                  className={cn("rounded px-2 py-1 transition", previewMode === "combined" ? "bg-white/15 text-white" : "text-white/60 hover:text-white")}
                >
                  Combined LLM Prompt
                </button>
                <button
                  type="button"
                  onClick={() => setPreviewMode("base")}
                  className={cn("rounded px-2 py-1 transition", previewMode === "base" ? "bg-white/15 text-white" : "text-white/60 hover:text-white")}
                >
                  Core Backend Only
                </button>
              </div>
            </div>
            <pre className="max-h-[540px] flex-1 overflow-y-auto whitespace-pre-wrap font-mono text-xs leading-relaxed text-ink-foreground/90">{previewText}</pre>
          </div>
        </div>
      </div>
    </>
  );
}
