import { z } from "zod";
import { friendlyError, isEscalated, type ChatResponse, type JsonValue } from "./support-api";
import { completedReply, type ReplyUpdate } from "./support-replies";
import { supportRequestBody, validateImage, validateMessage, type SupportImage } from "./support-request";

export type StreamRequest = { token: string; message: string; image: SupportImage | null; conversation_id?: string; company_id?: string; signal?: AbortSignal };
type Fallback = () => Promise<{ ok: true; data: ChatResponse } | { ok: false; error: string }>;

// Parse SSE lines rather than chunks, including split UTF-8 and CRLF delimiters.
export async function* readSse(body: ReadableStream<Uint8Array>): AsyncGenerator<{ event: string; data: string }> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "", event = "message";
  let data: string[] = [];
  function line(value: string) {
    if (value === "") {
      const result = data.length ? { event, data: data.join("\n") } : null;
      event = "message"; data = [];
      return result;
    }
    const colon = value.indexOf(":");
    const key = colon < 0 ? value : value.slice(0, colon);
    const raw = colon < 0 ? "" : value.slice(colon + 1);
    const valueText = raw.startsWith(" ") ? raw.slice(1) : raw;
    if (key === "event") event = valueText;
    if (key === "data") data.push(valueText);
    return null;
  }
  try {
    while (true) {
      const next = await reader.read();
      buffer += next.done ? decoder.decode() : decoder.decode(next.value, { stream: true });
      if (buffer.length > 1024 * 1024) throw new Error("The streaming reply is too large.");
      while (true) {
        const index = buffer.search(/[\r\n]/);
        if (index < 0 || (!next.done && buffer[index] === "\r" && index === buffer.length - 1)) break;
        const width = buffer[index] === "\r" && buffer[index + 1] === "\n" ? 2 : 1;
        const parsed = line(buffer.slice(0, index));
        buffer = buffer.slice(index + width);
        if (parsed) yield parsed;
      }
      if (next.done) break;
    }
    // Unterminated events must not be mistaken for a successful completion.
  } finally { await reader.cancel().catch(() => {}); reader.releaseLock(); }
}

const idSchema = z.object({ conversation_id: z.string().min(1) });
const jsonSchema: z.ZodType<JsonValue> = z.lazy(() => z.union([z.string(), z.number(), z.boolean(), z.null(), z.array(jsonSchema), z.record(jsonSchema)]));
const interruptSchema = idSchema.extend({ requires_input: z.boolean(), message: z.string().nullable().optional(), input_metadata: z.record(jsonSchema).nullable().optional() });
const completeSchema = z.object({
  conversation_id: z.string().min(1).optional(), status: z.string().min(1),
  message: z.string().nullable().optional(), requires_input: z.boolean().optional(),
  input_metadata: z.record(jsonSchema).nullable().optional(),
});

export async function* streamReply(request: StreamRequest, fallback: Fallback): AsyncGenerator<ReplyUpdate> {
  const image = validateImage(request.image);
  const message = validateMessage(request.message, !!image);
  const init = supportRequestBody({
    message,
    ...(request.conversation_id ? { conversation_id: request.conversation_id } : {}),
    ...(request.company_id ? { company_id: request.company_id } : {}),
  }, image);
  const response = await fetch("/api/support/stream", {
    ...init, ...(request.signal ? { signal: request.signal } : {}), cache: "no-store",
    headers: { authorization: `Bearer ${request.token}`, accept: "text/event-stream", ...(image ? {} : { "content-type": "application/json" }) },
  });
  // A 404 alone may mean a missing/private conversation, not a missing route.
  if ([405, 501].includes(response.status) || (response.status === 404 && response.headers.get("x-relay-stream-unavailable") === "true")) {
    await response.body?.cancel();
    if (request.signal?.aborted) throw new Error("The reply was cancelled.");
    for await (const update of completedReply(fallback())) {
      if (update.type === "complete" && request.conversation_id !== undefined && update.response.conversation_id !== request.conversation_id) {
        throw new Error("The reply referenced a different conversation. Please restore your conversation.");
      }
      yield update;
    }
    return;
  }
  if (!response.ok) {
    const body = await response.text();
    let error = friendlyError(response.status, body);
    try { const result = z.object({ error: z.string() }).safeParse(JSON.parse(body)); if (result.success) error = result.data.error; } catch { /* use safe HTTP error */ }
    throw new Error(error);
  }
  if (!response.body || !response.headers.get("content-type")?.includes("text/event-stream")) throw new Error("The assistant returned an unexpected streaming reply.");
  let id = request.conversation_id;
  let hasTokenText = false;
  let interrupt: z.infer<typeof interruptSchema> | undefined;
  for await (const event of readSse(response.body)) {
    if (!["conversation_started", "conversation_resumed", "token", "input_required", "complete", "error"].includes(event.event)) continue;
    let payload: unknown;
    try { payload = JSON.parse(event.data); } catch { throw new Error("The streaming reply couldn't be read. Please restore your conversation."); }
    // Validate every supplied ID before yielding any event that could change UI/storage.
    if (payload && typeof payload === "object" && "conversation_id" in payload) {
      const nextId = idSchema.parse(payload).conversation_id;
      if (id !== undefined && nextId !== id) throw new Error("The reply referenced a different conversation. Please restore your conversation.");
      id = nextId;
    }
    if (event.event === "conversation_started" || event.event === "conversation_resumed") {
      id = idSchema.parse(payload).conversation_id;
      yield { type: "conversation", id };
    } else if (event.event === "token") {
      const text = z.object({ content: z.string() }).parse(payload).content;
      hasTokenText ||= text.length > 0;
      yield { type: "delta", text };
    } else if (event.event === "input_required") {
      interrupt = interruptSchema.parse(payload);
      id = interrupt.conversation_id;
      yield { type: "input_required", conversationId: id, requiresInput: interrupt.requires_input, metadata: interrupt.input_metadata ?? null };
    } else if (event.event === "error") {
      const error = z.object({ message: z.string().optional() }).safeParse(payload);
      throw new Error(error.success ? error.data.message || "The reply was interrupted. Please restore your conversation." : "The reply was interrupted. Please restore your conversation.");
    } else {
      const final = completeSchema.parse(payload);
      id = final.conversation_id ?? id;
      if (!id) throw new Error("The reply has no conversation reference. Please try again.");
      const requiresInput = final.requires_input ?? interrupt?.requires_input;
      const metadata = final.input_metadata !== undefined ? final.input_metadata : interrupt?.input_metadata;
      const metadataMessage = interrupt?.input_metadata?.["message"];
      const interruptMessage = interrupt?.message || (typeof metadataMessage === "string" ? metadataMessage : undefined);
      const message = final.message ?? (!hasTokenText ? interruptMessage : undefined);
      yield { type: "complete", response: {
        conversation_id: id, status: requiresInput === true && !isEscalated(final.status) ? "awaiting_input" : final.status,
        ...(message !== undefined ? { message } : {}),
        ...(requiresInput !== undefined ? { requires_input: requiresInput } : {}),
        ...(metadata !== undefined ? { input_metadata: metadata } : {}),
      } };
      return;
    }
  }
  throw new Error("The reply was interrupted. Please restore your conversation before sending again.");
}