import { afterEach, describe, expect, it, vi } from "vitest";
import { getConversation, startConversation } from "@/lib/support-api.functions";

// Exercise validators and handlers without TanStack's browser RPC transport.
vi.mock("@tanstack/react-start", () => ({
  createServerFn: () => ({
    inputValidator: (validate: (value: unknown) => unknown) => ({
      handler: (handler: (ctx: { data: unknown }) => unknown) => ({ data }: { data: unknown }) => handler({ data: validate(data) }),
    }),
  }),
}));
vi.mock("@tanstack/react-start/server", () => ({ setResponseHeader: vi.fn() }));
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); vi.restoreAllMocks(); });

describe("per-customer backend proxy", () => {
  it("forwards each customer's own bearer token to the configurable backend", async () => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081/");
    const fetcher = vi.fn().mockImplementation(async () => Response.json({ conversation_id: "case", status: "awaiting_input", messages: [] }));
    vi.stubGlobal("fetch", fetcher);
    await getConversation({ data: { token: "customer-a-test-token", id: "case-a" } });
    await getConversation({ data: { token: "customer-b-test-token", id: "case-b" } });
    const first = fetcher.mock.calls[0];
    const second = fetcher.mock.calls[1];
    if (!first || !second) throw new Error("Expected both backend requests");
    expect(first[0]).toBe("http://backend:8081/api/conversations/case-a");
    expect(second[0]).toBe("http://backend:8081/api/conversations/case-b");
    expect(new Headers(first[1]?.headers).get("authorization")).toBe("Bearer customer-a-test-token");
    expect(new Headers(second[1]?.headers).get("authorization")).toBe("Bearer customer-b-test-token");
  });

  it("preserves HTTP status on failed history reads for safe restore handling", async () => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ detail: "Authentication service is unavailable." }, { status: 503 })));
    const result = await getConversation({ data: { token: "test-token", id: "case-a" } });
    expect(result.ok).toBe(false);
    if (result.ok) throw new Error("Expected a failed read");
    expect(result.status).toBe(503);
  });

  it("does not set JSON Content-Type when forwarding an image upload", async () => {
    vi.stubEnv("SUPPORT_API_URL", "http://backend:8081");
    const fetcher = vi.fn().mockResolvedValue(Response.json({ conversation_id: "case-image", status: "awaiting_input", message: "What happened?" }));
    vi.stubGlobal("fetch", fetcher);
    await startConversation({ data: { token: "test-token", message: "", image: { name: "error.png", type: "image/png", base64: "YQ==" } } });
    const first = fetcher.mock.calls[0];
    if (!first) throw new Error("Expected an upload request");
    expect(new Headers(first[1]?.headers).has("content-type")).toBe(false);
    expect(first[1]?.body).toBeInstanceOf(FormData);
    expect(first[1]?.body.get("message")).toBe("");
  });
});