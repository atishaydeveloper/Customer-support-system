import { createFileRoute } from "@tanstack/react-router";
import { useRef, useState } from "react";
import { FileText, Upload, Check, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/admin/PageHeader";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { documents as seed, pipelineSteps, type KbDocument } from "@/lib/mock-data";
import { useCompany } from "@/lib/company-context";

export const Route = createFileRoute("/admin/knowledge")({
  head: () => ({ meta: [
    { title: "Knowledge base — Relay" },
    { name: "description", content: "Review Relay knowledge documents and indexing status." },
    { property: "og:title", content: "Knowledge base — Relay" },
    { property: "og:description", content: "Review Relay knowledge documents and indexing status." },
    { property: "og:type", content: "website" },
    { name: "twitter:card", content: "summary" },
  ] }),
  component: Knowledge,
});

const statusVariant = { indexed: "success", processing: "warning", failed: "danger", inactive: "muted" } as const;

function Knowledge() {
  const { active } = useCompany();
  const [docs, setDocs] = useState<KbDocument[]>(seed);
  const [ingest, setIngest] = useState<{ name: string; step: number } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  async function upload(f: File) {
    for (let i = 0; i <= pipelineSteps.length; i++) {
      setIngest({ name: f.name, step: i });
      await new Promise((r) => setTimeout(r, 550));
    }
    setDocs((d) => [{ id: crypto.randomUUID(), title: f.name.replace(/\.pdf$/i, ""), version: "1.0", effectiveDate: new Date().toISOString().slice(0, 10), pages: 12, chunks: 54, status: "indexed", active: true, category: "New" }, ...d]);
    setIngest(null);
    toast.success(`${f.name} is now searchable`);
  }

  const totalChunks = docs.filter((d) => d.active).reduce((a, d) => a + d.chunks, 0);

  return (
    <>
      <PageHeader eyebrow={`Index · ${active.index}`} title="Knowledge base">
        <input ref={fileRef} type="file" accept=".pdf" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ""; }} />
        <Button onClick={() => fileRef.current?.click()} disabled={!!ingest}><Upload className="h-4 w-4" /> Upload PDF</Button>
      </PageHeader>

      <div className="mb-6 grid gap-4 md:grid-cols-3">
        <Stat k="Active documents" v={docs.filter((d) => d.active).length} />
        <Stat k="Searchable chunks" v={totalChunks} />
        <Stat k="Search mode" v="Semantic hybrid" />
      </div>

      {ingest && (
        <div className="mb-6 animate-rise rounded-xl border bg-card p-5 shadow-soft">
          <p className="mb-4 text-sm">Processing <b>{ingest.name}</b></p>
          <ol className="grid gap-2 md:grid-cols-7">
            {pipelineSteps.map((s, i) => (
              <li key={s} className="flex flex-col gap-2">
                <div className={`h-1.5 rounded-full ${i < ingest.step ? "bg-success" : i === ingest.step ? "bg-accent" : "bg-muted"}`} />
                <span className="flex items-center gap-1 text-xs text-muted-foreground">
                  {i < ingest.step ? <Check className="h-3 w-3 text-success" /> : i === ingest.step ? <Loader2 className="h-3 w-3 animate-spin" /> : null}{s}
                </span>
              </li>
            ))}
          </ol>
        </div>
      )}

      <div className="overflow-hidden rounded-xl border bg-card shadow-soft">
        <table className="w-full text-sm">
          <thead className="bg-muted/60 text-left text-muted-foreground">
            <tr>{["Document", "Version", "Effective", "Pages", "Chunks", "Status", "Active"].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y">
            {docs.map((d) => (
              <tr key={d.id} className={d.active ? "" : "opacity-60"}>
                <td className="px-4 py-3"><div className="flex items-center gap-3"><FileText className="h-4 w-4 text-primary" /><div><p className="font-medium">{d.title}</p><p className="text-xs text-muted-foreground">{d.category}</p></div></div></td>
                <td className="px-4 py-3 font-mono">v{d.version}</td>
                <td className="px-4 py-3 font-mono text-muted-foreground">{d.effectiveDate}</td>
                <td className="px-4 py-3">{d.pages}</td>
                <td className="px-4 py-3">{d.chunks}</td>
                <td className="px-4 py-3"><Badge variant={statusVariant[d.status]} className="capitalize">{d.status}</Badge></td>
                <td className="px-4 py-3"><Switch checked={d.active} onCheckedChange={(v) => setDocs((all) => all.map((x) => x.id === d.id ? { ...x, active: v, status: v ? "indexed" : "inactive" } : x))} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-xs text-muted-foreground">Inactive documents stay in the index but are never used as evidence.</p>
    </>
  );
}

function Stat({ k, v }: { k: string; v: string | number }) {
  return <div className="rounded-xl border bg-card p-5 shadow-soft"><p className="text-sm text-muted-foreground">{k}</p><p className="mt-1 font-display text-3xl">{v}</p></div>;
}
