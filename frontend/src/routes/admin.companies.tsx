import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import {
  Building2,
  Check,
  ExternalLink,
  Headphones,
  Plus,
  ArrowRight,
  BookOpen,
  ScrollText,
  Settings,
  Database,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/admin/PageHeader";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAdminSession } from "@/lib/admin-auth";
import { useCompany } from "@/lib/company-context";
import type { Company } from "@/lib/mock-data";

export const Route = createFileRoute("/admin/companies")({
  head: () => ({
    meta: [
      { title: "Companies — Relay Admin" },
      { name: "description", content: "Switch between companies and manage customer support configurations." },
      { property: "og:title", content: "Companies — Relay Admin" },
      { property: "og:description", content: "Switch between companies and manage customer support configurations." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: CompaniesPortal,
});

function CompaniesPortal() {
  const { session } = useAdminSession();
  const { companies, active, setActiveId, registerCompany } = useCompany();
  const isSuperadmin = session?.admin.role === "superadmin" && session?.admin.company_id === "*";
  const visibleCompanies = isSuperadmin
    ? companies
    : companies.filter((c) => c.id === session?.admin.company_id);
  const navigate = useNavigate();
  const [showAdd, setShowAdd] = useState(false);
  const [creating, setCreating] = useState(false);

  const [form, setForm] = useState({
    name: "",
    id: "",
    domain: "",
    supportEmail: "",
    tagline: "",
    greeting: "",
  });

  const handleNameChange = (name: string) => {
    const slug = name
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
    setForm((prev) => ({
      ...prev,
      name,
      id: prev.id ? prev.id : slug,
      domain: prev.domain ? prev.domain : slug ? `${slug}.com` : "",
      supportEmail: prev.supportEmail ? prev.supportEmail : slug ? `support@${slug}.com` : "",
    }));
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim() || !form.id.trim()) {
      toast.error("Company name and identifier are required.");
      return;
    }

    setCreating(true);
    try {
      const created = await registerCompany({
        id: form.id.trim().toLowerCase(),
        name: form.name.trim(),
        domain: form.domain.trim() || `${form.id}.com`,
        supportEmail: form.supportEmail.trim() || `support@${form.id}.com`,
        tagline: form.tagline.trim() || "Customer support and assistance.",
        greeting: form.greeting.trim() || `Hi! I'm the ${form.name.trim()} support assistant. How can I help you today?`,
        index: "crackers-customer-support-v2",
      });

      toast.success(`Registered ${created.name} successfully!`);
      setShowAdd(false);
      setForm({ name: "", id: "", domain: "", supportEmail: "", tagline: "", greeting: "" });
    } catch (err: any) {
      toast.error(`Failed to create company: ${err?.message || "Unknown error"}`);
    } finally {
      setCreating(false);
    }
  };

  const handleSwitch = (company: Company, redirectTo?: string) => {
    setActiveId(company.id);
    toast.success(`Active workspace switched to ${company.name}`);
    if (redirectTo) {
      void navigate({ to: redirectTo as any });
    }
  };

  return (
    <>
      <PageHeader eyebrow="Tenant Management" title="Company Portals">
        {isSuperadmin && (
          <Button
            onClick={() => setShowAdd(!showAdd)}
            variant={showAdd ? "outline" : "default"}
            className="gap-1.5"
          >
            <Plus className="h-4 w-4" />
            {showAdd ? "Close Form" : "Register Company"}
          </Button>
        )}
      </PageHeader>

      <p className="-mt-4 mb-8 max-w-2xl text-sm text-muted-foreground">
        Select a company below to manage its live dashboard metrics, chat conversations, uploaded knowledge base documents, and agent prompt configurations.
      </p>

      {/* Registration Form Card */}
      {showAdd && (
        <div className="mb-8 rounded-2xl border bg-card p-6 shadow-soft animate-in fade-in duration-200">
          <div className="mb-4 flex items-center justify-between border-b pb-3">
            <div>
              <h2 className="text-lg font-semibold">Register a New Company</h2>
              <p className="text-xs text-muted-foreground">
                Creates a new tenant workspace with isolated document indexing and default agent prompts.
              </p>
            </div>
          </div>
          <form onSubmit={handleCreate} className="grid gap-4 md:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="c-name">Company Name *</Label>
              <Input
                id="c-name"
                placeholder="e.g. Acme Corporation"
                value={form.name}
                onChange={(e) => handleNameChange(e.target.value)}
                required
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="c-id">Unique Identifier (ID / Slug) *</Label>
              <Input
                id="c-id"
                placeholder="e.g. acme"
                value={form.id}
                onChange={(e) => setForm({ ...form, id: e.target.value })}
                required
                className="font-mono"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="c-domain">Website Domain</Label>
              <Input
                id="c-domain"
                placeholder="e.g. acme.com"
                value={form.domain}
                onChange={(e) => setForm({ ...form, domain: e.target.value })}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="c-email">Escalation Email</Label>
              <Input
                id="c-email"
                type="email"
                placeholder="e.g. support@acme.com"
                value={form.supportEmail}
                onChange={(e) => setForm({ ...form, supportEmail: e.target.value })}
              />
            </div>

            <div className="space-y-1.5 md:col-span-2">
              <Label htmlFor="c-tagline">Tagline</Label>
              <Input
                id="c-tagline"
                placeholder="e.g. Reliable industrial products and 24/7 technical assistance."
                value={form.tagline}
                onChange={(e) => setForm({ ...form, tagline: e.target.value })}
              />
            </div>

            <div className="space-y-1.5 md:col-span-2">
              <Label htmlFor="c-greeting">Chat Greeting</Label>
              <Textarea
                id="c-greeting"
                rows={2}
                placeholder="Greeting message shown to customers when starting a chat..."
                value={form.greeting}
                onChange={(e) => setForm({ ...form, greeting: e.target.value })}
              />
            </div>

            <div className="flex gap-3 md:col-span-2 pt-2">
              <Button type="submit" disabled={creating}>
                {creating ? "Creating Company…" : "Save & Activate Workspace"}
              </Button>
              <Button type="button" variant="ghost" onClick={() => setShowAdd(false)}>
                Cancel
              </Button>
            </div>
          </form>
        </div>
      )}

      {/* Grid of Company Portals */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-2">
        {visibleCompanies.map((c) => {
          const isActive = c.id === active.id;
          return (
            <div
              key={c.id}
              className={`group relative flex flex-col justify-between rounded-2xl border bg-card p-6 shadow-soft transition-all duration-200 hover:shadow-md ${
                isActive ? "border-primary ring-1 ring-primary/40 bg-card/90" : "hover:border-foreground/20"
              }`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-accent font-display text-2xl font-bold text-accent-foreground shadow-sm">
                      {c.name[0]}
                    </div>
                    <div>
                      <h3 className="text-xl font-semibold tracking-tight">{c.name}</h3>
                      <span className="font-mono text-xs text-muted-foreground">{c.domain}</span>
                    </div>
                  </div>
                  {isActive ? (
                    <Badge variant="default" className="gap-1 bg-primary text-primary-foreground font-medium">
                      <Check className="h-3 w-3" /> Active Workspace
                    </Badge>
                  ) : (
                    <Badge variant="secondary" className="font-mono text-xs font-normal">
                      ID: {c.id}
                    </Badge>
                  )}
                </div>

                <p className="mt-4 text-sm text-muted-foreground line-clamp-2">
                  {c.tagline || "Customer support and assistance portal."}
                </p>

                <div className="mt-4 rounded-xl border bg-muted/40 p-3 text-xs text-muted-foreground">
                  <p className="line-clamp-2 italic">“{c.greeting}”</p>
                </div>

                <div className="mt-4 space-y-1.5 border-t pt-3 text-xs text-muted-foreground">
                  <div className="flex items-center gap-2">
                    <Headphones className="h-3.5 w-3.5 text-foreground/60" />
                    <span>{c.supportEmail}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Database className="h-3.5 w-3.5 text-foreground/60" />
                    <span className="font-mono">{c.index}</span>
                  </div>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="mt-6 border-t pt-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-8 gap-1 text-xs"
                      onClick={() => handleSwitch(c, "/admin/knowledge")}
                      title="Manage Knowledge Base"
                    >
                      <BookOpen className="h-3.5 w-3.5" />
                      Docs
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-8 gap-1 text-xs"
                      onClick={() => handleSwitch(c, "/admin/prompts")}
                      title="Manage Agent Prompts"
                    >
                      <ScrollText className="h-3.5 w-3.5" />
                      Prompts
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-8 gap-1 text-xs"
                      onClick={() => handleSwitch(c, "/admin/company")}
                      title="Edit Settings"
                    >
                      <Settings className="h-3.5 w-3.5" />
                      Settings
                    </Button>
                  </div>

                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant={isActive ? "secondary" : "default"}
                      className="h-8 gap-1 text-xs"
                      onClick={() => handleSwitch(c, "/admin")}
                    >
                      {isActive ? "Open Dashboard" : "Switch Workspace"}
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>

                <div className="mt-3 flex justify-end">
                  <Button variant="link" size="sm" asChild className="h-auto p-0 text-xs text-muted-foreground hover:text-foreground">
                    <Link to="/support" search={{ company: c.id }}>
                      Test Customer Chat <ExternalLink className="ml-1 h-3 w-3" />
                    </Link>
                  </Button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </>
  );
}
