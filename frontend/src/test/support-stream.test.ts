// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";
import { readSse, streamReply } from "@/lib/support-stream";
import { consumeReplyUpdates } from "@/lib/support-replies";

const event = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
function body(text: string, split = false) {
  const bytes = new TextEncoder().encode(text);
  return new ReadableStream<Uint8Array>({ start(controller) {
    if (split) for (const byte of bytes) controller.enqueue(Uint8Array.of(byte));
    else controller.enqueue(bytes);
    controller.close();
  } });
}
const input = { token: "test-token", message: "Order A", image: null };
const fallback = vi.fn(async () => ({ ok: true as const, data: { conversation_id: "json-case", status: "awaiting_input", message: "JSON answer" } }));
afterEach(() => { vi.unstubAllGlobals(); fallback.mockClear(); });

describe("real SSE replies", () => {
  it("parses byte-split UTF-8, CRLF, comments and multiline data", async () => {
    const events = [];
    for await (const item of readSse(body(': heartbeat\r\nevent: token\r\ndata: {\r\ndata: "content":"Café ✓"}\r\n\r\n', true))) events.push(item);
    expect(events).toEqual([{ event: "token", data: '{\n"content":"Café ✓"}' }]);
  });

  it("appends data.content, preserves interrupt metadata and completes one reply", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(
      event("conversation_started", { conversation_id: "c1" }) + event("token", { content: "Your " }) + event("token", { content: "order ✓" }) +
      event("input_required", { conversation_id: "c1", requires_input: true, input_metadata: { question: "date" } }) + event("complete", { status: "completed", requires_input: true }), true), { headers: { "content-type": "text/event-stream" } })));
    const texts: string[] = [], ids: string[] = [];
    const result = await consumeReplyUpdates(streamReply(input, fallback), (text) => texts.push(text), (update) => { if (update.type === "conversation") ids.push(update.id); });
    expect(texts).toEqual(["Your ", "Your order ✓"]);
    expect(ids).toEqual(["c1"]);
    expect(result).toEqual({ conversation_id: "c1", status: "awaiting_input", message: "Your order ✓", requires_input: true, input_metadata: { question: "date" } });
    expect(fallback).not.toHaveBeenCalled();
  });

  it("uses the final message and false requires_input instead of duplicating tokens or retaining an interrupt", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(event("token", { content: "Draft" }) + event("input_required", { conversation_id: "c2", requires_input: true }) + event("complete", { status: "completed", message: "Final", requires_input: false })), { headers: { "content-type": "text/event-stream" } })));
    const result = await consumeReplyUpdates(streamReply({ ...input, conversation_id: "c2" }, fallback), () => {});
    expect(result.message).toBe("Final");
    expect(result.requires_input).toBe(false);
    expect(result.status).toBe("completed");
  });

  it.each([405, 501])("uses JSON fallback only when SSE is unsupported (%s)", async (status) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status })));
    expect((await consumeReplyUpdates(streamReply(input, fallback), () => {})).message).toBe("JSON answer");
    expect(fallback).toHaveBeenCalledTimes(1);
  });

  it.each([401, 403, 404, 409, 422, 500, 502])("never retries another POST on HTTP %s", async (status) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status })));
    await expect(consumeReplyUpdates(streamReply(input, fallback), () => {})).rejects.toThrow();
    expect(fallback).not.toHaveBeenCalled();
  });

  it("falls back on 404 only with the proxy's explicit unavailable-route marker", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 404, headers: { "x-relay-stream-unavailable": "true" } })));
    expect((await consumeReplyUpdates(streamReply(input, fallback), () => {})).message).toBe("JSON answer");
    expect(fallback).toHaveBeenCalledTimes(1);
  });

  it("preserves continuation 404 without replaying the request", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ error: "We couldn't find that conversation." }, { status: 404 })));
    await expect(consumeReplyUpdates(streamReply({ ...input, conversation_id: "missing-case" }, fallback), () => {})).rejects.toThrow("We couldn't find that conversation.");
    expect(fallback).not.toHaveBeenCalled();
  });

  it.each([
    { message: "Please provide your account identifier...", input_metadata: { message: "Metadata fallback" } },
    { input_metadata: { message: "Please provide your account identifier..." } },
  ])("finalizes an interrupt-only prompt with top-level then metadata precedence", async (prompt) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(event("input_required", { conversation_id: "account-case", requires_input: true, ...prompt }) + event("complete", { conversation_id: "account-case", status: "awaiting_input", requires_input: true })), { headers: { "content-type": "text/event-stream" } })));
    const texts: string[] = [];
    const result = await consumeReplyUpdates(streamReply(input, fallback), text => texts.push(text));
    expect(result.message).toBe("Please provide your account identifier...");
    expect(result.status).toBe("awaiting_input");
    expect(result.requires_input).toBe(true);
    expect(texts).toEqual([]);
  });

  it("does not replace or duplicate streamed tokens with an interrupt prompt", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(event("token", { content: "Streamed question" }) + event("input_required", { conversation_id: "account-case", requires_input: true, message: "Interrupt question", input_metadata: { message: "Metadata question" } }) + event("complete", { conversation_id: "account-case", status: "awaiting_input", requires_input: true })), { headers: { "content-type": "text/event-stream" } })));
    const result = await consumeReplyUpdates(streamReply(input, fallback), () => {});
    expect(result.message).toBe("Streamed question");
  });

  it.each(["conversation_started", "conversation_resumed", "input_required", "complete", "token", "error"])("rejects a mismatched ID in %s before yielding it", async (name) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(event("conversation_started", { conversation_id: "original-case" }) + event(name, { conversation_id: "other-case", requires_input: true, status: "awaiting_input", content: "Other text", message: "Other prompt" })), { headers: { "content-type": "text/event-stream" } })));
    const ids: string[] = [];
    await expect(consumeReplyUpdates(streamReply(input, fallback), () => {}, update => { if (update.type === "conversation") ids.push(update.id); })).rejects.toThrow("different conversation");
    expect(ids).toEqual(["original-case"]);
    expect(fallback).not.toHaveBeenCalled();
  });

  it("checks resumed IDs against the continuation request ID", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(event("conversation_resumed", { conversation_id: "other-case" })), { headers: { "content-type": "text/event-stream" } })));
    await expect(consumeReplyUpdates(streamReply({ ...input, conversation_id: "original-case" }, fallback), () => {})).rejects.toThrow("different conversation");
  });

  it("accepts matching IDs across all events of a continuation stream", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(event("conversation_resumed", { conversation_id: "same-case" }) + event("token", { conversation_id: "same-case", content: "Matching reply" }) + event("input_required", { conversation_id: "same-case", requires_input: true }) + event("complete", { conversation_id: "same-case", status: "awaiting_input", requires_input: true })), { headers: { "content-type": "text/event-stream" } })));
    const result = await consumeReplyUpdates(streamReply({ ...input, conversation_id: "same-case" }, fallback), () => {});
    expect(result.conversation_id).toBe("same-case");
    expect(result.message).toBe("Matching reply");
  });

  it("accepts a matching JSON continuation fallback ID", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 405 })));
    const result = await consumeReplyUpdates(streamReply({ ...input, conversation_id: "json-case" }, fallback), () => {});
    expect(result.conversation_id).toBe("json-case");
    expect(result.message).toBe("JSON answer");
  });

  it("rejects a mismatched JSON continuation fallback before yielding messages", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 405 })));
    const updates: unknown[] = [];
    await expect(consumeReplyUpdates(streamReply({ ...input, conversation_id: "original-case" }, fallback), () => {}, update => updates.push(update))).rejects.toThrow("different conversation");
    expect(updates).toEqual([]);
    expect(fallback).toHaveBeenCalledTimes(1);
  });

  it.each([
    event("token", { content: "Partial" }),
    event("error", { message: "Assistant unavailable" }),
    'event: complete\ndata: {"status":"completed"}',
    'event: token\ndata: not-json\n\n',
  ])("rejects interrupted/malformed/error streams without fallback", async (text) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body(text), { headers: { "content-type": "text/event-stream" } })));
    await expect(consumeReplyUpdates(streamReply(input, fallback), () => {})).rejects.toThrow();
    expect(fallback).not.toHaveBeenCalled();
  });

  it("sends an image-only continuation as multipart with a per-user bearer token and no manual boundary", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(body(event("complete", { status: "awaiting_input", requires_input: true })), { headers: { "content-type": "text/event-stream" } }));
    vi.stubGlobal("fetch", fetcher);
    await consumeReplyUpdates(streamReply({ ...input, message: "", conversation_id: "image-case", image: { name: "error.jpeg", type: "image/jpeg", base64: "YQ==" } }, fallback), () => {});
    const init = fetcher.mock.calls[0]?.[1] as RequestInit | undefined;
    if (!init || !(init.body instanceof FormData)) throw new Error("Expected multipart");
    expect(new Headers(init.headers).get("authorization")).toBe("Bearer test-token");
    expect(new Headers(init.headers).has("content-type")).toBe(false);
    expect(init.body.get("conversation_id")).toBe("image-case");
    expect(init.body.get("message")).toBe("");
    expect(init.body.get("image")).toBeInstanceOf(Blob);
  });
});