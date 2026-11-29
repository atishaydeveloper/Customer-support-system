import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/admin/PageHeader";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useCompany } from "@/lib/company-context";
import type { Company } from "@/lib/mock-data";

export const Route = createFileRoute("/admin/company")({
  head: () => ({ meta: [
    { title: "Company settings — Relay" },
    { name: "description", content: "Review Relay company branding and customer support settings." },
    { property: "og:title", content: "Company settings — Relay" },
    { property: "og:description", content: "Review Relay company branding and customer support settings." },
    { property: "og:type", content: "website" },
    { name: "twitter:card", content: "summary" },
  ] }),
  component: CompanyPage,
});

const fields: { k: keyof Company; label: string; hint: string }[] = [
  { k: "name", label: "Company name", hint: "Fills {{company_name}} in every prompt" },
  { k: "domain", label: "Website", hint: "Fills {{company_domain}}" },
  { k: "supportEmail", label: "Escalation email", hint: "Where handover emails are sent" },
  { k: "tagline", label: "Tagline", hint: "Shown on the customer help page" },
  { k: "index", label: "Search index", hint: "Knowledge base used for answers" },
];

function CompanyPage() {
  const { active, updateActive } = useCompany();
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateActive(active);
      toast.success("Company details saved");
    } catch {
      toast.error("Failed to save company details");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader eyebrow="Settings" title="Company">
        <Button onClick={handleSave} disabled={saving}>{saving ? "Saving…" : "Save"}</Button>
      </PageHeader>
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <div className="space-y-5 rounded-xl border bg-card p-6 shadow-soft">
          {fields.map((f) => (
            <div key={f.k} className="grid gap-1.5">
              <Label htmlFor={f.k}>{f.label}</Label>
              <Input id={f.k} value={active[f.k]} onChange={(e) => void updateActive({ [f.k]: e.target.value })} className={f.k === "index" ? "font-mono" : ""} />
              <p className="text-xs text-muted-foreground">{f.hint}</p>
            </div>
          ))}
          <div className="grid gap-1.5">
            <Label htmlFor="greeting">Chat greeting</Label>
            <Textarea id="greeting" value={active.greeting} onChange={(e) => void updateActive({ greeting: e.target.value })} rows={3} />
          </div>
        </div>
        <div className="space-y-4">
          <div className="rounded-xl border bg-ink p-6 text-ink-foreground">
            <p className="eyebrow mb-4 !text-ink-foreground/60">Switching companies</p>
            <ol className="space-y-4 text-sm">
              <li><b>1. Knowledge base.</b> <span className="opacity-75">Upload the new company's documents.</span> <Link to="/admin/knowledge" className="text-accent underline-offset-2 hover:underline">Open</Link></li>
              <li><b>2. Company details.</b> <span className="opacity-75">Name, website and email here feed every prompt.</span></li>
              <li><b>3. Check prompts.</b> <span className="opacity-75">Preview them with the new name.</span> <Link to="/admin/prompts" className="text-accent underline-offset-2 hover:underline">Open</Link></li>
            </ol>
          </div>
          <div className="rounded-xl border bg-card p-5 shadow-soft">
            <p className="eyebrow mb-3">Customer preview</p>
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-accent font-display font-semibold text-accent-foreground">{active.name[0] ?? "?"}</div>
              <div><p className="font-medium">{active.name} Support</p><p className="text-xs text-muted-foreground">{active.tagline}</p></div>
            </div>
            <p className="mt-4 rounded-lg bg-muted p-3 text-sm">{active.greeting}</p>
          </div>
        </div>
      </div>
    </>
  );
}
