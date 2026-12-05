import type { Company, KbDocument, AgentPrompt, Conversation } from "./mock-data";
import {
  clearAdminSession,
  getAdminToken,
  setAdminSession,
  type AdminSession,
} from "./admin-auth";

export interface AdminAccessInfo {
  user_id: string;
  email: string | null;
  full_name?: string | null;
  company_id?: string | null;
  is_admin: boolean;
  is_superadmin: boolean;
  allowed_companies: string[];
}

export interface CompanyMetrics {
  stats: { k: string; v: string; d: string }[];
  weeklyVolume: { day: string; conversations: number; escalated: number }[];
  needsTeam: {
    id: string;
    subject: string;
    customer: string;
    updated: string;
    severity: "low" | "medium" | "high" | "critical";
  }[];
}

export function getBackendBase(): string {
  if (typeof import.meta !== "undefined" && import.meta.env?.VITE_SUPPORT_API_URL) {
    return String(import.meta.env.VITE_SUPPORT_API_URL).replace(/\/$/, "");
  }
  if (typeof process !== "undefined" && process.env?.SUPPORT_API_URL) {
    return String(process.env.SUPPORT_API_URL).replace(/\/$/, "");
  }
  return "http://127.0.0.1:8081";
}

export async function apiCall<T>(path: string, init?: RequestInit): Promise<T> {
  const base = getBackendBase();
  const url = `${base}${path}`;

  const headers: Record<string, string> = {
    "ngrok-skip-browser-warning": "1",
    ...((init?.headers as Record<string, string>) || {}),
  };
  if (!headers["Authorization"] && !headers["authorization"] && typeof window !== "undefined") {
    const token = getAdminToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }
  if (!(init?.body instanceof FormData)) {
    headers["content-type"] = "application/json";
  }

  const res = await fetch(url, {
    ...init,
    cache: "no-store",
    signal: AbortSignal.timeout(30_000),
    headers,
  });

  if (!res.ok) {
    const errorText = await res.text().catch(() => "");
    let detail = errorText || res.statusText;
    try {
      const parsed = JSON.parse(errorText);
      if (parsed?.detail) detail = String(parsed.detail);
    } catch {
      // Keep raw errorText when response is not JSON
    }
    throw new Error(`Admin API error (${res.status}): ${detail}`);
  }

  return (await res.json()) as T;
}

export function normalizeCompany(c: any): Company {
  return {
    id: String(c.id),
    name: String(c.name || ""),
    domain: String(c.domain || ""),
    supportEmail: String(c.supportEmail || c.support_email || ""),
    tagline: String(c.tagline || ""),
    greeting: String(c.greeting || ""),
    index: String(c.index || ""),
  };
}

export function normalizeDocument(d: any): KbDocument {
  return {
    id: String(d.id),
    title: String(d.title || ""),
    version: String(d.version || "1.0"),
    effectiveDate: String(d.effectiveDate || d.effective_date || new Date().toISOString().slice(0, 10)),
    pages: Number(d.pages || 0),
    chunks: Number(d.chunks || 0),
    status: d.status as any,
    active: Boolean(d.active),
    category: String(d.category || "General"),
  };
}

export function normalizePrompt(p: any): AgentPrompt {
  return {
    id: String(p.id),
    name: String(p.name || ""),
    role: String(p.role || ""),
    template: String(p.template || ""),
    ...(p.basePrompt || p.base_prompt ? { basePrompt: String(p.basePrompt ?? p.base_prompt) } : {}),
  };
}

// ---------------------------------------------------------------------------
// Client API Functions
// ---------------------------------------------------------------------------

export async function fetchCompanies(): Promise<Company[]> {
  const raw = await apiCall<any[]>("/api/companies");
  return raw.map(normalizeCompany);
}

async function authPost<T>(path: string, body: Record<string, any>): Promise<T> {
  const base = getBackendBase();
  const res = await fetch(`${base}${path}`, {
    method: "POST",
    cache: "no-store",
    signal: AbortSignal.timeout(30_000),
    headers: {
      "ngrok-skip-browser-warning": "1",
      "content-type": "application/json",
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const errorText = await res.text().catch(() => "");
    let detail = errorText || res.statusText;
    try {
      const parsed = JSON.parse(errorText);
      if (parsed?.detail) detail = String(parsed.detail);
    } catch {
      // Ignore JSON parse error
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function adminLogin(
  companyId: string,
  email: string,
  password: string
): Promise<AdminSession> {
  const data = await authPost<AdminSession>("/api/admin/auth/login", {
    companyId,
    email,
    password,
  });
  setAdminSession(data);
  return data;
}

export async function adminRegister(payload: {
  companyId: string;
  email: string;
  password: string;
  fullName?: string;
  companyName?: string;
  domain?: string;
  supportEmail?: string;
  tagline?: string;
  greeting?: string;
  inviteCode?: string;
}): Promise<AdminSession & { company?: Company }> {
  const data = await authPost<{ token: string; admin: AdminSession["admin"]; company?: any }>(
    "/api/admin/auth/register",
    payload
  );
  const session: AdminSession = { token: data.token, admin: data.admin };
  setAdminSession(session);
  return {
    ...session,
    ...(data.company ? { company: normalizeCompany(data.company) } : {}),
  };
}

export function adminLogout(): void {
  clearAdminSession();
}

export async function createCompanyInvite(companyId: string): Promise<{
  company_id: string;
  invite_code: string;
  expires_at: string;
}> {
  return await apiCall(`/api/admin/companies/${encodeURIComponent(companyId)}/invites`, {
    method: "POST",
  });
}

export async function fetchAdminMe(): Promise<AdminAccessInfo> {
  return await apiCall<AdminAccessInfo>("/api/admin/me");
}

export async function createCompany(data: {
  id: string;
  name: string;
  domain?: string;
  supportEmail?: string;
  tagline?: string;
  greeting?: string;
  index?: string;
}): Promise<Company> {
  const body: Record<string, any> = {
    id: data.id,
    name: data.name,
  };
  if (data.domain) body.domain = data.domain;
  if (data.supportEmail) body.supportEmail = data.supportEmail;
  if (data.tagline) body.tagline = data.tagline;
  if (data.greeting) body.greeting = data.greeting;
  if (data.index) body.index = data.index;

  const raw = await apiCall<any>("/api/admin/companies", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return normalizeCompany(raw);
}

export async function fetchCompany(companyId: string): Promise<Company> {
  const raw = await apiCall<any>(`/api/admin/companies/${encodeURIComponent(companyId)}`);
  return normalizeCompany(raw);
}

export async function fetchCompanyMetrics(companyId: string): Promise<CompanyMetrics> {
  return await apiCall<CompanyMetrics>(`/api/admin/companies/${encodeURIComponent(companyId)}/metrics`);
}

export async function fetchCompanyConversations(companyId: string): Promise<Conversation[]> {
  const raw = await apiCall<any[]>(`/api/admin/companies/${encodeURIComponent(companyId)}/conversations`);
  return raw as Conversation[];
}

export async function fetchCompanyPrompts(companyId: string): Promise<AgentPrompt[]> {
  const raw = await apiCall<any[]>(`/api/admin/companies/${encodeURIComponent(companyId)}/prompts`);
  return raw.map(normalizePrompt);
}

export async function updateCompanyPrompt(
  companyId: string,
  promptKey: string,
  template: string
): Promise<AgentPrompt> {
  const raw = await apiCall<any>(
    `/api/admin/companies/${encodeURIComponent(companyId)}/prompts/${encodeURIComponent(promptKey)}`,
    {
      method: "PATCH",
      body: JSON.stringify({ template }),
    }
  );
  return normalizePrompt(raw);
}

export async function fetchCompanyDocuments(companyId: string): Promise<KbDocument[]> {
  const raw = await apiCall<any[]>(`/api/admin/companies/${encodeURIComponent(companyId)}/knowledge`);
  return raw.map(normalizeDocument);
}

export async function toggleDocumentActive(
  companyId: string,
  documentId: string,
  active: boolean
): Promise<boolean> {
  await apiCall<any>(
    `/api/admin/companies/${encodeURIComponent(companyId)}/knowledge/${encodeURIComponent(documentId)}`,
    {
      method: "PATCH",
      body: JSON.stringify({ active }),
    }
  );
  return true;
}

export async function updateCompanyDetails(
  companyId: string,
  patch: Partial<Company>
): Promise<Company> {
  const body: Record<string, any> = {};
  if (patch.name !== undefined) body.name = patch.name;
  if (patch.domain !== undefined) body.domain = patch.domain;
  if (patch.supportEmail !== undefined) body.supportEmail = patch.supportEmail;
  if (patch.tagline !== undefined) body.tagline = patch.tagline;
  if (patch.greeting !== undefined) body.greeting = patch.greeting;
  if (patch.index !== undefined) body.index = patch.index;

  const raw = await apiCall<any>(`/api/admin/companies/${encodeURIComponent(companyId)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return normalizeCompany(raw);
}

export async function uploadCompanyDocument(
  companyId: string,
  file: File,
  title?: string,
  category?: string
): Promise<KbDocument> {
  const formData = new FormData();
  formData.append("file", file, file.name);
  if (title) formData.append("title", title);
  if (category) formData.append("category", category);

  const raw = await apiCall<any>(
    `/api/admin/companies/${encodeURIComponent(companyId)}/knowledge/upload`,
    {
      method: "POST",
      body: formData,
    }
  );
  return normalizeDocument(raw);
}
