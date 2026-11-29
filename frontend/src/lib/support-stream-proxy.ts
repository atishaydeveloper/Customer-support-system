import { friendlyError, imageProblem } from "./support-api";
import { validateMessage } from "./support-request";

// FastAPI validates the customer's token and ownership before opening SSE.
export async function proxySupportStream(request: Request): Promise<Response> {
  const headers = { "Cache-Control": "no-store" };
  const fail = (error: string, status: number) => Response.json({ error }, { status, headers });
  const authorization = request.headers.get("authorization");
  if (!authorization || !/^Bearer \S+$/i.test(authorization)) return fail("Please sign in to chat with support.", 401);
  const origin = request.headers.get("origin");
  if (origin && origin !== new URL(request.url).origin) return fail("This request isn't allowed.", 403);
  const base = process.env["SUPPORT_API_URL"]?.trim();
  if (!base) return fail("The support assistant isn't connected yet.", 503);
  let body: string | FormData;
  let id: string | undefined;
  try {
    // Bound uploads even without Content-Length; successful replies are never buffered.
    if (!request.body) return fail("Provide a message or an image.", 422);
    const reader = request.body.getReader();
    const chunks: Uint8Array[] = [];
    let size = 0;
    try {
      while (true) {
        const next = await reader.read();
        if (next.done) break;
        size += next.value.byteLength;
        if (size > 6 * 1024 * 1024) { await reader.cancel(); return fail("That image is larger than 5 MB.", 413); }
        chunks.push(next.value);
      }
    } finally { reader.releaseLock(); }
    const bytes = new Uint8Array(size);
    let offset = 0;
    for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
    const incoming = new Response(bytes, { headers: { "content-type": request.headers.get("content-type") ?? "" } });
    if (request.headers.get("content-type")?.includes("multipart/form-data")) {
      const form = await incoming.formData();
      const image = form.get("image");
      if (image !== null && typeof image === "string") throw new Error("Invalid image upload.");
      if (image) {
        const problem = imageProblem(image.type, image.size);
        if (problem) return fail(problem, image.size > 5 * 1024 * 1024 ? 413 : 422);
      }
      const rawId = form.get("conversation_id");
      if (rawId !== null && typeof rawId !== "string") throw new Error("Invalid conversation reference.");
      id = rawId ?? undefined;
      const rawCompanyId = form.get("company_id");
      body = new FormData();
      body.set("message", validateMessage(form.get("message"), !!image));
      if (image) body.set("image", image, image.name);
      if (id !== undefined) body.set("conversation_id", id);
      if (rawCompanyId && typeof rawCompanyId === "string") body.set("company_id", rawCompanyId);
    } else if (request.headers.get("content-type")?.includes("application/json")) {
      const data: unknown = await incoming.json();
      if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("Invalid message.");
      const fields = data as Record<string, unknown>;
      const rawId = fields["conversation_id"];
      if (rawId !== undefined && typeof rawId !== "string") throw new Error("Invalid conversation reference.");
      id = rawId;
      const companyId = fields["company_id"];
      body = JSON.stringify({
        message: validateMessage(fields["message"], false),
        ...(id !== undefined ? { conversation_id: id } : {}),
        ...(typeof companyId === "string" ? { company_id: companyId } : {}),
      });
    } else return fail("Unsupported message format.", 415);
    if (id !== undefined && (!id.trim() || id.length > 200)) throw new Error("Invalid conversation reference.");
  } catch (e) { return fail(e instanceof Error ? e.message : "Invalid message.", 422); }
  try {
    const response = await fetch(base.replace(/\/$/, "") + (id ? "/api/conversations/continue/stream" : "/api/conversations/stream"), {
      method: "POST", body, redirect: "manual", cache: "no-store",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(300_000)]),
      headers: { authorization, accept: "text/event-stream", "ngrok-skip-browser-warning": "1", ...(typeof body === "string" ? { "content-type": "application/json" } : {}) },
    });
    if (!response.ok) {
      const body = await response.text();
      // Require an explicit route-level code; never infer unavailable SSE from a generic 404.
      let streamUnavailable = false;
      if (response.status === 404) {
        try {
          const data: unknown = JSON.parse(body);
          streamUnavailable = !!data && typeof data === "object" && "code" in data && data.code === "streaming_route_unavailable";
        } catch { /* Ambiguous responses remain application errors. */ }
      }
      return Response.json({ error: friendlyError(response.status, body) }, {
        status: response.status, headers: { ...headers, ...(streamUnavailable ? { "X-Relay-Stream-Unavailable": "true" } : {}) },
      });
    }
    if (!response.body || !response.headers.get("content-type")?.includes("text/event-stream")) {
      await response.body?.cancel();
      return fail("The assistant returned an unexpected reply. Please restore your conversation before trying again.", 502);
    }
    return new Response(response.body, { headers: { ...headers, "Content-Type": "text/event-stream; charset=utf-8", "X-Accel-Buffering": "no" } });
  } catch { return fail("We couldn't reach the support assistant. Please try again.", 502); }
}