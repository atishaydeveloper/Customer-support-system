// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";
import { proxySupportStream } from "@/lib/support-stream-proxy";

const request = (data: unknown = { message: "Where is order A?" }, token = "Bearer customer-token") => new Request("http://localhost:8080/api/support/stream", { method: "POST", headers: { authorization: token, "content-type": "application/json" }, body: JSON.stringify(data) });
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

describe("streaming HTTP proxy", () => {
  it.each([
    { code: "streaming_route_unavailable" },
    { detail: "Conversation not found" },
    { detail: "Not Found" },
    { code: "conversation_not_found" },
  ])("marks only an explicit streaming-route 404 as eligible for fallback", async (data) => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(data, { status: 404 })));
    const response = await proxySupportStream(request({ message: "Follow up", conversation_id: "case-1" }));
    expect(response.status).toBe(404);
    expect(response.headers.get("x-relay-stream-unavailable")).toBe("code" in data && data.code === "streaming_route_unavailable" ? "true" : null);
  });

  it("forwards each customer token and streams the first bytes before upstream finishes", async () => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081/");
    let controller: ReadableStreamDefaultController<Uint8Array> | undefined;
    const upstream = new ReadableStream<Uint8Array>({ start(c) { controller = c; c.enqueue(new TextEncoder().encode(": heartbeat\n\n")); } });
    const fetcher = vi.fn().mockResolvedValue(new Response(upstream, { headers: { "content-type": "text/event-stream" } }));
    vi.stubGlobal("fetch", fetcher);
    const response = await proxySupportStream(request());
    expect(fetcher.mock.calls[0]?.[0]).toBe("http://backend:8081/api/conversations/stream");
    const init = fetcher.mock.calls[0]?.[1] as RequestInit | undefined;
    expect(new Headers(init?.headers).get("authorization")).toBe("Bearer customer-token");
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("x-accel-buffering")).toBe("no");
    const reader = response.body?.getReader();
    if (!reader || !controller) throw new Error("Missing stream");
    const first = await reader.read();
    expect(new TextDecoder().decode(first.value)).toBe(": heartbeat\n\n");
    controller.close();
    expect((await reader.read()).done).toBe(true);
  });

  it("forwards multipart continuation with the original image and generated boundary", async () => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081");
    const fetcher = vi.fn().mockResolvedValue(new Response(": heartbeat\n\n", { headers: { "content-type": "text/event-stream" } }));
    vi.stubGlobal("fetch", fetcher);
    const form = new FormData();
    form.set("message", ""); form.set("conversation_id", "case-1"); form.set("image", new Blob(["jpeg"], { type: "image/jpeg" }), "error.jpeg");
    await proxySupportStream(new Request("http://localhost:8080/api/support/stream", { method: "POST", headers: { authorization: "Bearer customer-b-token" }, body: form }));
    expect(fetcher.mock.calls[0]?.[0]).toBe("http://backend:8081/api/conversations/continue/stream");
    const init = fetcher.mock.calls[0]?.[1] as RequestInit | undefined;
    if (!init || !(init.body instanceof FormData)) throw new Error("Expected multipart");
    expect(new Headers(init.headers).has("content-type")).toBe(false);
    expect(new Headers(init.headers).get("authorization")).toBe("Bearer customer-b-token");
    expect(init.body.get("message")).toBe("");
    expect(init.body.get("conversation_id")).toBe("case-1");
    const image = init.body.get("image");
    if (!image || typeof image === "string") throw new Error("Missing image");
    expect(await image.text()).toBe("jpeg");
  });

  it("rejects missing credentials without contacting FastAPI", async () => {
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    expect((await proxySupportStream(request(undefined, ""))).status).toBe(401);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("preserves backend authentication failures without exposing backend details", async () => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("private provider diagnostic", { status: 403 })));
    const response = await proxySupportStream(request());
    expect(response.status).toBe(403);
    expect(await response.text()).not.toContain("private provider diagnostic");
  });

  it("rejects messages over 500 characters before forwarding", async () => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081");
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    expect((await proxySupportStream(request({ message: "a".repeat(501) }))).status).toBe(422);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("rejects cross-origin requests before contacting the backend", async () => {
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    const incoming = request(); incoming.headers.set("origin", "https://another-site.example");
    expect((await proxySupportStream(incoming)).status).toBe(403);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it.each([5 * 1024 * 1024, 5 * 1024 * 1024 + 1])("enforces the 5 MB image limit (%s bytes)", async (size) => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081");
    const fetcher = vi.fn().mockResolvedValue(new Response(": heartbeat\n\n", { headers: { "content-type": "text/event-stream" } }));
    vi.stubGlobal("fetch", fetcher);
    const form = new FormData();
    form.set("message", ""); form.set("image", new Blob([new Uint8Array(size)], { type: "image/png" }), "screen.png");
    const response = await proxySupportStream(new Request("http://localhost:8080/api/support/stream", { method: "POST", headers: { authorization: "Bearer test-token" }, body: form }));
    expect(response.status).toBe(size === 5 * 1024 * 1024 ? 200 : 413);
    expect(fetcher).toHaveBeenCalledTimes(size === 5 * 1024 * 1024 ? 1 : 0);
  });
});