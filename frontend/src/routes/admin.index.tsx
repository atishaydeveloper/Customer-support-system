import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/admin/PageHeader";
import { SeverityBadge } from "@/components/admin/badges";
import { useCompany } from "@/lib/company-context";
import { fetchCompanyMetrics, type CompanyMetrics } from "@/lib/admin-api";

const defaultVolume = [
  { day: "Mon", conversations: 0, escalated: 0 },
  { day: "Tue", conversations: 0, escalated: 0 },
  { day: "Wed", conversations: 0, escalated: 0 },
  { day: "Thu", conversations: 0, escalated: 0 },
  { day: "Fri", conversations: 0, escalated: 0 },
  { day: "Sat", conversations: 0, escalated: 0 },
  { day: "Sun", conversations: 0, escalated: 0 },
];

export const Route = createFileRoute("/admin/")({
  head: () => ({ meta: [
    { title: "Support overview — Relay" },
    { name: "description", content: "Review Relay support volume, resolutions and escalations." },
    { property: "og:title", content: "Support overview — Relay" },
    { property: "og:description", content: "Review Relay support volume, resolutions and escalations." },
    { property: "og:type", content: "website" },
    { name: "twitter:card", content: "summary" },
  ] }),
  component: Overview,
});

function Overview() {
  const { active } = useCompany();
  const [metrics, setMetrics] = useState<CompanyMetrics | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let ignore = false;
    setLoading(true);
    void fetchCompanyMetrics(active.id)
      .then((res) => {
        if (!ignore && res) setMetrics(res);
      })
      .catch((err) => {
        console.error("fetchCompanyMetrics failed:", err);
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => { ignore = true; };
  }, [active.id]);

  const stats = metrics?.stats ?? [
    { k: "Conversations (7d)", v: loading ? "…" : "0", d: "0 all time" },
    { k: "Resolved by assistant", v: loading ? "…" : "0%", d: "0 conversations" },
    { k: "Escalated to team", v: loading ? "…" : "0", d: "0% of total" },
    { k: "Active documents", v: loading ? "…" : "0", d: active.index },
  ];

  const volume = metrics?.weeklyVolume ?? defaultVolume;
  const max = Math.max(1, ...volume.map((d) => d.conversations));

  const needsTeam = metrics?.needsTeam ?? [];
  return (
    <>
      <PageHeader eyebrow={active.name} title="Overview" />
      <div className="grid gap-4 md:grid-cols-4">
        {stats.map((s) => (
          <div key={s.k} className="rounded-xl border bg-card p-5 shadow-soft">
            <p className="text-sm text-muted-foreground">{s.k}</p>
            <p className="mt-2 font-display text-4xl">{s.v}</p>
            <p className="mt-1 font-mono text-xs text-muted-foreground">{s.d}</p>
          </div>
        ))}
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div className="rounded-xl border bg-card p-6 shadow-soft">
          <div className="mb-6 flex items-center justify-between">
            <h2 className="text-xl">This week</h2>
            <div className="flex gap-4 text-xs text-muted-foreground">
              <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-sm bg-primary" />Conversations</span>
              <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-sm bg-accent" />Escalated</span>
            </div>
          </div>
          <div className="flex h-48 items-end gap-4">
            {volume.map((d) => (
              <div key={d.day} className="flex flex-1 flex-col items-center gap-2">
                <div className="flex h-40 w-full items-end gap-1">
                  <div className="flex-1 rounded-t bg-primary" style={{ height: `${(d.conversations / max) * 100}%` }} />
                  <div className="flex-1 rounded-t bg-accent" style={{ height: `${(d.escalated / max) * 100}%` }} />
                </div>
                <span className="font-mono text-xs text-muted-foreground">{d.day}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="rounded-xl border bg-card p-6 shadow-soft">
          <h2 className="mb-4 text-xl">Needs your team</h2>
          <ul className="divide-y">
            {needsTeam.length === 0 ? (
              <li className="py-8 text-center text-sm text-muted-foreground">
                No escalated cases requiring attention right now.
              </li>
            ) : (
              needsTeam.map((c) => (
                <li key={c.id}>
                  <Link to="/admin/conversations" search={{ id: c.id }} className="flex items-center justify-between gap-3 py-3 hover:text-primary">
                    <div className="min-w-0"><p className="truncate font-medium">{c.subject}</p><p className="text-sm text-muted-foreground">{c.customer} · {c.updated}</p></div>
                    <SeverityBadge s={c.severity} />
                  </Link>
                </li>
              ))
            )}
          </ul>
        </div>
      </div>
    </>
  );
}
