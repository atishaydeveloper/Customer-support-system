import { describe, expect, it, vi, afterEach } from "vitest";
import {
  normalizeCompany,
  normalizeDocument,
  normalizePrompt,
  fetchCompanies,
  fetchAdminMe,
  fetchCompany,
  fetchCompanyMetrics,
  fetchCompanyConversations,
  fetchCompanyPrompts,
  updateCompanyPrompt,
  fetchCompanyDocuments,
  toggleDocumentActive,
  updateCompanyDetails,
  createCompany,
} from "@/lib/admin-api";

describe("Admin API Normalizers", () => {
  it("normalizes company responses safely handling snake_case and camelCase", () => {
    const raw = {
      id: "test-co",
      name: "Test Company",
      domain: "test.co",
      support_email: "help@test.co",
      tagline: "Quality tests",
      greeting: "Hello from test!",
      index: "test-index",
    };
    const comp = normalizeCompany(raw);
    expect(comp.id).toBe("test-co");
    expect(comp.name).toBe("Test Company");
    expect(comp.supportEmail).toBe("help@test.co");
    expect(comp.domain).toBe("test.co");
  });

  it("normalizes document records with defaults", () => {
    const raw = {
      id: "doc-1",
      title: "User Guide",
      fileName: "guide.pdf",
      version: "2.0",
      effectiveDate: "2026-11-01",
      pages: 15,
      chunks: 45,
      status: "indexed",
      active: true,
      category: "Guides",
    };
    const doc = normalizeDocument(raw);
    expect(doc.id).toBe("doc-1");
    expect(doc.pages).toBe(15);
    expect(doc.chunks).toBe(45);
    expect(doc.active).toBe(true);
    expect(doc.category).toBe("Guides");
  });

  it("normalizes prompt definitions", () => {
    const raw = {
      id: "intent",
      name: "Intent Classifier",
      role: "Classifies intent",
      template: "Classify {{company_name}}",
      basePrompt: "Core backend prompt for intent",
    };
    const p = normalizePrompt(raw);
    expect(p.id).toBe("intent");
    expect(p.template).toBe("Classify {{company_name}}");
    expect(p.basePrompt).toBe("Core backend prompt for intent");
  });
});

describe("Admin API Endpoints (Mocked)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("fetches companies and maps them correctly", async () => {
    const mockData = [
      { id: "crackers", name: "Crackers", domain: "crackers.shop", support_email: "support@crackers.shop" },
      { id: "northwind", name: "Northwind Outdoors", domain: "northwind.co", support_email: "help@northwind.co" },
    ];
    const fetchMock = vi.fn().mockResolvedValue(Response.json(mockData));
    vi.stubGlobal("fetch", fetchMock);

    const companies = await fetchCompanies();
    expect(companies.length).toBe(2);
    expect(companies[0]?.id).toBe("crackers");
    expect(companies[0]?.supportEmail).toBe("support@crackers.shop");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/companies"),
      expect.anything()
    );
  });

  it("fetches admin session status via /api/admin/me", async () => {
    const mockMe = {
      user_id: "u1",
      email: "admin@example.com",
      is_admin: true,
      is_superadmin: true,
      allowed_companies: [],
    };
    const fetchMock = vi.fn().mockResolvedValue(Response.json(mockMe));
    vi.stubGlobal("fetch", fetchMock);

    const me = await fetchAdminMe();
    expect(me.is_admin).toBe(true);
    expect(me.is_superadmin).toBe(true);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/admin/me"),
      expect.anything()
    );
  });

  it("fetches company metrics with stats, volume and escalations", async () => {
    const mockMetrics = {
      stats: [{ k: "Conversations (7d)", v: "25", d: "27 all time" }],
      weeklyVolume: [{ day: "Mon", conversations: 5, escalated: 1 }],
      needsTeam: [{ id: "c1", subject: "Refund delayed", customer: "Customer", updated: "1 hr ago", severity: "high" }],
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(mockMetrics)));

    const metrics = await fetchCompanyMetrics("crackers");
    expect(metrics.stats.length).toBe(1);
    expect(metrics.stats[0]?.v).toBe("25");
    expect(metrics.needsTeam[0]?.id).toBe("c1");
  });

  it("fetches documents and toggles active state", async () => {
    const mockDocs = [
      { id: "doc-1", title: "Policy", fileName: "policy.pdf", version: "1.0", pages: 10, chunks: 30, status: "indexed", active: true, category: "Policy" },
    ];
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(Response.json(mockDocs))
      .mockResolvedValueOnce(Response.json({ id: "doc-1", active: false }));
    vi.stubGlobal("fetch", fetchMock);

    const docs = await fetchCompanyDocuments("crackers");
    expect(docs.length).toBe(1);
    expect(docs[0]?.title).toBe("Policy");

    const ok = await toggleDocumentActive("crackers", "doc-1", false);
    expect(ok).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("fetches conversations with message transcripts", async () => {
    const mockConvs = [
      {
        id: "c-101",
        customer: "Customer",
        subject: "Order inquiry",
        intent: "General Inquiry",
        status: "completed",
        messages: [{ role: "customer", text: "Where is order 123?" }],
      },
    ];
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(mockConvs)));

    const convs = await fetchCompanyConversations("crackers");
    expect(convs.length).toBe(1);
    expect(convs[0]?.id).toBe("c-101");
    expect(convs[0]?.messages.length).toBe(1);
  });

  it("updates company details and prompts via PATCH", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(Response.json({ id: "crackers", name: "Crackers Brand", domain: "crackers.shop", support_email: "team@crackers.shop" }))
      .mockResolvedValueOnce(Response.json({ id: "intent", name: "Intent Classifier", template: "Updated template" }));
    vi.stubGlobal("fetch", fetchMock);

    const updatedComp = await updateCompanyDetails("crackers", { name: "Crackers Brand" });
    expect(updatedComp.name).toBe("Crackers Brand");

    const updatedPrompt = await updateCompanyPrompt("crackers", "intent", "Updated template");
    expect(updatedPrompt.template).toBe("Updated template");
  });

  it("creates a new company via POST", async () => {
    const mockCreated = {
      id: "acme",
      name: "Acme Corp",
      domain: "acme.com",
      support_email: "help@acme.com",
      tagline: "Industrial excellence",
      greeting: "Hello from Acme!",
      index: "crackers-customer-support-v2",
    };
    const fetchMock = vi.fn().mockResolvedValue(Response.json(mockCreated));
    vi.stubGlobal("fetch", fetchMock);

    const comp = await createCompany({
      id: "acme",
      name: "Acme Corp",
      domain: "acme.com",
      supportEmail: "help@acme.com",
    });

    expect(comp.id).toBe("acme");
    expect(comp.name).toBe("Acme Corp");
    expect(comp.supportEmail).toBe("help@acme.com");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/admin/companies"),
      expect.objectContaining({ method: "POST" })
    );
  });
});
