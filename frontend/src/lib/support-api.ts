// Pure mapping between the Crackers Support API and chat UI messages.
export type JsonValue = string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };
export interface ChatResponse {
  conversation_id: string;
  status: string;
  message?: string | null;
  requires_input?: boolean;
  input_metadata?: Record<string, JsonValue> | null;
}
export interface ConversationDetail {
  conversation_id: string;
  status: string;
  messages: { role: "user" | "assistant"; content: string; image_url?: string | null }[];
}
export type UiMsg =
  | { role: "customer"; text: string; image?: string }
  | { role: "assistant"; kind: "text"; text: string }
  | { role: "assistant"; kind: "escalation"; ticket: string };

export function isEscalated(status: string) {
  return /escalat/i.test(status);
}

// Relay multi-request architecture: A conversation can continue across multiple requests.
// Both completed and escalated requests yield precontext and allow new requests to be routed within the same conversation.
// Only explicitly closed or archived conversations prevent further automated chat turns.
export function canContinueConversation(status: string, _requiresInput?: boolean): boolean {
  if (status === "closed" || status === "archived") return false;
  return true;
}

export function conversationStoreKey(userId: string, companyId?: string): string {
  if (companyId) return `relay.conversation_id.${userId}.${companyId}`;
  return `relay.conversation_id.${userId}`;
}

export function mapReply(r: ChatResponse): UiMsg[] {
  const out: UiMsg[] = [];
  if (r.message) out.push({ role: "assistant", kind: "text", text: r.message });
  if (isEscalated(r.status)) out.push({ role: "assistant", kind: "escalation", ticket: r.conversation_id.slice(0, 8).toUpperCase() });
  return out;
}

export function mapHistory(d: ConversationDetail): UiMsg[] {
  const out: UiMsg[] = d.messages.map((m) =>
    m.role === "user" ? { role: "customer", text: m.content, ...(m.image_url ? { image: m.image_url } : {}) } : { role: "assistant", kind: "text", text: m.content },
  );
  if (isEscalated(d.status)) out.push({ role: "assistant", kind: "escalation", ticket: d.conversation_id.slice(0, 8).toUpperCase() });
  return out;
}

export function friendlyError(status: number, body: string): string {
  if (status === 401) return "Your session has expired. Please sign out and sign in again.";
  if (status === 403) return "You don't have access to this conversation.";
  if (status === 404) return "We couldn't find that conversation.";
  if (status === 409) return "This conversation is no longer waiting for a reply. Start a new chat.";
  if (status === 413) return "That image is larger than 5 MB.";
  if (status === 415) return "Please attach a PNG or JPG image.";
  if (status === 429) return "Too many requests. Please wait a moment and try again.";
  if (status === 422) {
    try {
      const detail: unknown = (JSON.parse(body) as { detail?: unknown }).detail;
      const msg = typeof detail === "string" ? detail : Array.isArray(detail) && typeof detail[0]?.msg === "string" ? detail[0].msg as string : null;
      if (msg) return `Your message couldn't be sent: ${msg}.`;
    } catch { /* ignore */ }
    return "Your message couldn't be sent. Please keep it under 500 characters.";
  }
  return "Our support assistant is having trouble right now. Please try again.";
}

export const IMAGE_TYPES = ["image/png", "image/jpeg"];
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
export function imageProblem(type: string, size: number): string | null {
  if (!IMAGE_TYPES.includes(type)) return "Please attach a PNG or JPG image.";
  if (size === 0) return "That image is empty. Please choose another image.";
  if (size > MAX_IMAGE_BYTES) return "That image is larger than 5 MB.";
  return null;
}
