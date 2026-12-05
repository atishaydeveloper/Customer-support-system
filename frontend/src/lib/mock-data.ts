// Sample data shaped like the backend's LangGraph state & Azure AI Search chunks.
// Replace with real API calls when the Python backend is wired in.

export type Intent = "Billing" | "Technical Support" | "General Inquiry" | "Unsupported";
export type Severity = "low" | "medium" | "high" | "critical";
export type Action = "ask_followup" | "proceed" | "escalate" | "exit";

export interface Company {
  id: string;
  name: string;
  domain: string;
  supportEmail: string;
  tagline: string;
  greeting: string;
  index: string;
}

export const companies: Company[] = [
  {
    id: "crackers",
    name: "Crackers",
    domain: "crackers.shop",
    supportEmail: "support@crackers.shop",
    tagline: "Orders, delivery and account support.",
    greeting: "Hi! I'm the Crackers support assistant. Ask me about orders, delivery, refunds or your account.",
    index: "crackers-kb-v3",
  },
  {
    id: "northwind",
    name: "Northwind Outdoors",
    domain: "northwind.co",
    supportEmail: "help@northwind.co",
    tagline: "Gear for the long way round.",
    greeting: "Hello from Northwind. How can we help with your gear today?",
    index: "northwind-kb-v1",
  },
];

export interface KbDocument {
  id: string;
  title: string;
  version: string;
  effectiveDate: string;
  pages: number;
  chunks: number;
  status: "indexed" | "processing" | "failed" | "inactive";
  active: boolean;
  category: string;
}

export const documents: KbDocument[] = [
  { id: "doc-acc", title: "Customer Accounts & Authentication", version: "2.1", effectiveDate: "2026-08-01", pages: 14, chunks: 62, status: "indexed", active: true, category: "Accounts" },
  { id: "doc-ord", title: "Orders and Order Status", version: "3.0", effectiveDate: "2026-09-12", pages: 22, chunks: 97, status: "indexed", active: true, category: "Orders" },
  { id: "doc-shp", title: "Shipping & Delivery Policy", version: "1.4", effectiveDate: "2026-07-20", pages: 11, chunks: 48, status: "indexed", active: true, category: "Shipping" },
  { id: "doc-ret", title: "Returns, Exchanges and Refunds", version: "2.0", effectiveDate: "2026-10-01", pages: 18, chunks: 81, status: "indexed", active: true, category: "Refunds" },
  { id: "doc-pay", title: "Payments", version: "1.2", effectiveDate: "2026-06-15", pages: 9, chunks: 37, status: "processing", active: true, category: "Billing" },
  { id: "doc-trb", title: "Website & App Troubleshooting", version: "1.7", effectiveDate: "2026-09-30", pages: 26, chunks: 113, status: "indexed", active: true, category: "Technical" },
  { id: "doc-esc", title: "Support Escalation Policies", version: "1.1", effectiveDate: "2026-05-01", pages: 7, chunks: 29, status: "indexed", active: true, category: "Policy" },
  { id: "doc-ret-old", title: "Returns, Exchanges and Refunds", version: "1.3", effectiveDate: "2025-11-01", pages: 16, chunks: 70, status: "inactive", active: false, category: "Refunds" },
];

export const pipelineSteps = [
  "PDF extraction",
  "Heading hierarchy",
  "Boilerplate removal",
  "Page-scoped chunking",
  "Metadata enrichment",
  "Embeddings",
  "Upload to search index",
];

export interface Conversation {
  id: string;
  customer: string;
  email: string;
  subject: string;
  intent: Intent;
  severity: Severity;
  action: Action;
  resolution: "resolved" | "unresolved";
  satisfaction: "satisfied" | "neutral" | "frustrated";
  escalated: boolean;
  updated: string;
  messages: { role: "customer" | "assistant"; text: string; image?: string | null; imageUrl?: string | null }[];
  collected: string[];
  gaps: string[];
  reasoning: string;
  searchQuery?: string;
  evidence?: { doc: string; section: string; pages: string; relevance: "high" | "partial" | "low" }[];
}

export const conversations: Conversation[] = [
  {
    id: "c-1042", customer: "Ananya Rao", email: "ananya@example.com",
    subject: "Refund not received after return", intent: "Billing", severity: "high",
    action: "escalate", resolution: "unresolved", satisfaction: "frustrated", escalated: true, updated: "4 min ago",
    messages: [
      { role: "customer", text: "I returned my order 12 days ago and still haven't got my refund." },
      { role: "assistant", text: "Sorry about the wait. Could you share your order number and the date the return was picked up?" },
      { role: "customer", text: "CRK-88213, picked up on Nov 8. The tracking says delivered to the warehouse." },
      { role: "assistant", text: "Thanks. Refunds are issued within 7 business days after inspection, so yours is overdue. I've passed this to our billing team with your details — you'll get an email shortly." },
    ],
    collected: ["Order CRK-88213", "Return picked up Nov 8", "Warehouse delivery confirmed"],
    gaps: ["Current refund status (live system)"],
    reasoning: "Refund exceeds documented 7-business-day window; live payment state unavailable to workflow.",
    searchQuery: "refund timeline after return inspection overdue",
    evidence: [
      { doc: "Returns, Exchanges and Refunds", section: "4 › Refund timelines", pages: "6–7", relevance: "high" },
      { doc: "Support Escalation Policies", section: "2 › Billing escalations", pages: "3", relevance: "high" },
    ],
  },
  {
    id: "c-1041", customer: "Marcus Lee", email: "marcus@example.com",
    subject: "Checkout button greyed out", intent: "Technical Support", severity: "medium",
    action: "proceed", resolution: "resolved", satisfaction: "satisfied", escalated: false, updated: "18 min ago",
    messages: [
      { role: "customer", text: "I can't click Place order, it's grey. Screenshot attached." },
      { role: "assistant", text: "The screenshot shows the delivery pincode field is empty — the button unlocks once it's filled. Could you try that?" },
      { role: "customer", text: "That was it, thanks!" },
    ],
    collected: ["Screenshot: pincode field empty", "Browser: Chrome desktop"],
    gaps: [],
    reasoning: "Form validation blocking submit; documented in checkout troubleshooting.",
    searchQuery: "place order button disabled checkout validation",
    evidence: [{ doc: "Website & App Troubleshooting", section: "3 › Checkout", pages: "9", relevance: "high" }],
  },
  {
    id: "c-1040", customer: "Priya Nair", email: "priya@example.com",
    subject: "Do you deliver to Shillong?", intent: "General Inquiry", severity: "low",
    action: "exit", resolution: "resolved", satisfaction: "satisfied", escalated: false, updated: "1 hr ago",
    messages: [
      { role: "customer", text: "Do you deliver to Shillong?" },
      { role: "assistant", text: "Yes — standard delivery to Shillong takes 5–7 business days." },
    ],
    collected: ["Destination: Shillong"], gaps: [],
    reasoning: "Answerable from shipping policy.",
    searchQuery: "delivery coverage north east timelines",
    evidence: [{ doc: "Shipping & Delivery Policy", section: "1 › Coverage", pages: "2", relevance: "high" }],
  },
  {
    id: "c-1039", customer: "Daniel Okafor", email: "daniel@example.com",
    subject: "Can't log in — OTP never arrives", intent: "Technical Support", severity: "high",
    action: "ask_followup", resolution: "unresolved", satisfaction: "neutral", escalated: false, updated: "2 hr ago",
    messages: [
      { role: "customer", text: "OTP never arrives when I log in." },
      { role: "assistant", text: "Is the OTP going to your phone or email, and have you checked spam?" },
    ],
    collected: ["Login via OTP fails"], gaps: ["OTP channel", "Spam folder checked?"],
    reasoning: "Need channel before retrieving authentication troubleshooting.",
  },
  {
    id: "c-1038", customer: "Sofia Martins", email: "sofia@example.com",
    subject: "Charged twice for one order", intent: "Billing", severity: "critical",
    action: "escalate", resolution: "unresolved", satisfaction: "frustrated", escalated: true, updated: "3 hr ago",
    messages: [{ role: "customer", text: "My card was charged twice for order CRK-87990!" }],
    collected: ["Order CRK-87990", "Duplicate charge reported"], gaps: ["Bank statement reference"],
    reasoning: "Duplicate charge requires payment-system investigation.",
  },
];

export const weeklyVolume = [
  { day: "Mon", conversations: 142, escalated: 11 },
  { day: "Tue", conversations: 168, escalated: 14 },
  { day: "Wed", conversations: 155, escalated: 9 },
  { day: "Thu", conversations: 190, escalated: 17 },
  { day: "Fri", conversations: 176, escalated: 12 },
  { day: "Sat", conversations: 121, escalated: 6 },
  { day: "Sun", conversations: 98, escalated: 5 },
];

export interface AgentPrompt {
  id: string;
  name: string;
  role: string;
  template: string;
  basePrompt?: string;
}

export const agentPrompts: AgentPrompt[] = [
  { id: "intent", name: "Intent Classifier", role: "Classifies the request into a support category.",
    template: "You are the intent classifier for {{company_name}} customer support.\nClassify the customer's message into one of: Billing, Technical Support, General Inquiry, Unsupported.\nDo not diagnose the issue or answer it." },
  { id: "image", name: "Image Analyser", role: "Extracts visible facts from screenshots.",
    template: "You analyse screenshots sent to {{company_name}} support.\nList only what is visibly present: error messages, codes, URLs on {{company_domain}}, field and button states.\nSeparate observations from interpretations." },
  { id: "reasoner", name: "Reasoner", role: "Owns severity, gaps and escalation decisions.",
    template: "You maintain the case understanding for {{company_name}}.\nAssess severity, track collected and missing information, and decide whether escalation is warranted.\nNever assume the customer completed a suggested step unless they say so." },
  { id: "followup", name: "Follow-up Agent", role: "Chooses ask_followup / proceed / escalate / exit.",
    template: "Decide the next action for this {{company_name}} support case: ask_followup, proceed, escalate or exit.\nAsk at most one focused question at a time." },
  { id: "query", name: "Retrieval Query Generator", role: "Writes the knowledge-base search query.",
    template: "Write a focused search query over the {{company_name}} knowledge base using the original issue and collected facts." },
  { id: "curator", name: "Solution Curator", role: "Builds the Evidence Sheet.",
    template: "Assess retrieved {{company_name}} documentation for relevance, applicability, knowledge gaps and unsupported procedures." },
  { id: "builder", name: "Solution Builder", role: "Writes the customer-facing answer.",
    template: "Write the reply as {{company_name}} support.\nSeparate: Company-recommended steps, Additional troubleshooting suggestions (clearly marked unofficial), Next steps.\nFor further help, point customers to {{support_email}}." },
  { id: "handlers", name: "Billing & Tech Handlers", role: "Prepare and email escalations.",
    template: "Prepare an internal escalation for the {{company_name}} team and email it to {{support_email}}.\nDistinguish confirmed customer actions from suggested but unconfirmed ones." },
];

export function fillPrompt(t: string, c: Company) {
  return t
    .replaceAll("{{company_name}}", c.name)
    .replaceAll("{{company_domain}}", c.domain)
    .replaceAll("{{support_email}}", c.supportEmail);
}
