import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect } from "react";
import { ShieldCheck } from "lucide-react";
import { ChatPanel } from "@/components/support/ChatPanel";
import { useCompany } from "@/lib/company-context";

export const Route = createFileRoute("/support")({
  head: () => ({
    meta: [
      { title: "Help centre chat — Relay" },
      { name: "description", content: "Chat with the support assistant about orders, delivery, refunds and your account." },
      { property: "og:title", content: "Help centre chat" },
      { property: "og:description", content: "Get answers about orders, delivery, refunds and your account." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  validateSearch: (s: Record<string, unknown>): { company?: string } =>
    typeof s["company"] === "string" ? { company: s["company"] } : {},
  component: SupportPage,
});

function SupportPage() {
  const { company } = Route.useSearch();
  const { active, setActiveId, companies } = useCompany();

  useEffect(() => {
    if (company && companies.some((c) => c.id === company)) {
      setActiveId(company);
    }
  }, [company, companies, setActiveId]);

  return (
    <div className="grid h-screen grid-rows-[auto_1fr] bg-background md:grid-cols-[320px_1fr] md:grid-rows-1">
      <aside className="flex flex-col justify-between bg-ink p-6 text-ink-foreground md:p-8">
        <div>
          <Link to="/" className="eyebrow !text-ink-foreground/60">← Relay demo</Link>
          <div className="mt-8 flex h-12 w-12 items-center justify-center rounded-xl bg-accent font-display text-2xl font-semibold text-accent-foreground">{active.name[0]}</div>
          <h1 className="mt-4 text-3xl">{active.name} Help</h1>
          <p className="mt-2 text-sm opacity-70">{active.tagline}</p>
        </div>
        <div className="hidden space-y-4 text-sm opacity-80 md:block">
          <p className="flex gap-2"><ShieldCheck className="h-4 w-4 shrink-0" /> Answers come from {active.name}'s official help articles.</p>
          <p>Need a person? Unresolved cases can be passed to the appropriate support team.</p>
        </div>
      </aside>
      <main className="mx-auto flex h-full min-h-0 w-full max-w-3xl flex-col">
        <ChatPanel />
      </main>
    </div>
  );
}
