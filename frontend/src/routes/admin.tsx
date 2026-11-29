import { createFileRoute, Link, Outlet } from "@tanstack/react-router";
import { BookOpen, Building2, LayoutDashboard, MessagesSquare, ScrollText, ExternalLink, Settings, Store } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useCompany } from "@/lib/company-context";

export const Route = createFileRoute("/admin")({
  head: () => ({
    meta: [
      { title: "Admin console — Relay" },
      { name: "description", content: "Manage conversations, knowledge base, prompts and company settings." },
      { property: "og:title", content: "Relay admin console" },
      { property: "og:description", content: "Manage conversations, knowledge base, prompts and company settings." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: AdminLayout,
});

const nav = [
  { to: "/admin", label: "Overview", icon: LayoutDashboard, exact: true },
  { to: "/admin/companies", label: "Companies", icon: Store },
  { to: "/admin/conversations", label: "Conversations", icon: MessagesSquare },
  { to: "/admin/knowledge", label: "Knowledge base", icon: BookOpen },
  { to: "/admin/prompts", label: "Agent prompts", icon: ScrollText },
  { to: "/admin/company", label: "Settings", icon: Settings },
] as const;

function AdminLayout() {
  const { companies, active, setActiveId } = useCompany();
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col bg-sidebar p-4 text-sidebar-foreground">
        <Link to="/" className="px-2 font-display text-xl font-semibold">Relay<span className="text-sidebar-primary">.</span></Link>
        <div className="mt-6">
          <div className="mb-2 flex items-center justify-between px-2">
            <p className="eyebrow !text-sidebar-foreground/50">Workspace</p>
            <Link to="/admin/companies" className="text-[11px] text-sidebar-primary hover:underline">
              Portal →
            </Link>
          </div>
          <Select value={active.id} onValueChange={setActiveId}>
            <SelectTrigger className="border-sidebar-border bg-sidebar-accent text-sidebar-accent-foreground"><SelectValue /></SelectTrigger>
            <SelectContent>
              {companies.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        <nav className="mt-6 flex flex-1 flex-col gap-1">
          {nav.map((n) => (
            <Link key={n.to} to={n.to} activeOptions={{ exact: "exact" in n }}
              className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm opacity-75 transition hover:bg-sidebar-accent hover:opacity-100 data-[status=active]:bg-sidebar-accent data-[status=active]:opacity-100 data-[status=active]:text-sidebar-primary">
              <n.icon className="h-4 w-4" /> {n.label}
            </Link>
          ))}
        </nav>
        <Link to="/support" search={{ company: active.id }} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm opacity-70 hover:opacity-100">
          <ExternalLink className="h-4 w-4" /> Open customer chat
        </Link>
      </aside>
      <main className="min-w-0 flex-1 p-8 lg:p-10"><Outlet /></main>
    </div>
  );
}
