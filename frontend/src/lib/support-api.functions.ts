import { createServerFn } from "@tanstack/react-start";
import { setResponseHeader } from "@tanstack/react-start/server";
import { friendlyError, type ChatResponse, type ConversationDetail } from "./support-api";
import { validateImage, validateMessage, supportRequestBody, type SupportImage } from "./support-request";

type Result<T> = { ok: true; data: T } | { ok: false; error: string; status?: number };

async function call<T>(token: string, path: string, init?: RequestInit): Promise<Result<T>> {
  setResponseHeader("Cache-Control", "no-store");
  const base = process.env["SUPPORT_API_URL"];
  if (!base) return { ok: false, error: "The support assistant isn't connected yet." };
  if (!token) return { ok: false, error: "Please sign in to chat with support." };
  try {
    const isForm = init?.body instanceof FormData;
    const res = await fetch(base.replace(/\/$/, "") + path, {
      ...init,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(90_000),
      headers: {
        ...(isForm ? {} : { "content-type": "application/json" }),
        authorization: `Bearer ${token}`,
        "ngrok-skip-browser-warning": "1",
      },
    });
    const body = await res.text();
    if (!res.ok) {
      console.error("support api", path, res.status);
      return { ok: false, error: friendlyError(res.status, body), status: res.status };
    }
    return { ok: true, data: JSON.parse(body) as T };
  } catch (e) {
    console.error("support api", path, e);
    return { ok: false, error: "We couldn't reach the support assistant. Please try again." };
  }
}

// The customer's own sign-in token is forwarded; the backend validates it.
const tok = (d: unknown) => String((d as { token?: unknown })?.token ?? "");
type StartIn = { token: string; message: string; image?: SupportImage | null; company_id?: string };
type ContinueIn = StartIn & { conversation_id: string };

export const startConversation = createServerFn({ method: "POST" })
  .inputValidator((d: StartIn) => {
    const i = validateImage(d.image);
    return {
      token: tok(d),
      message: validateMessage(d.message, !!i),
      image: i,
      company_id: d.company_id ? String(d.company_id) : undefined,
    };
  })
  .handler(({ data }) =>
    call<ChatResponse>(
      data.token,
      "/api/conversations",
      supportRequestBody(
        {
          message: data.message,
          ...(data.company_id ? { company_id: data.company_id } : {}),
        },
        data.image,
      ),
    ),
  );

export const continueConversation = createServerFn({ method: "POST" })
  .inputValidator((d: ContinueIn) => { const i = validateImage(d.image); return { token: tok(d), conversation_id: String(d.conversation_id), message: validateMessage(d.message, !!i), image: i }; })
  .handler(({ data }) => call<ChatResponse>(data.token, "/api/conversations/continue", supportRequestBody({ conversation_id: data.conversation_id, message: data.message }, data.image)));

export const getConversation = createServerFn({ method: "POST" })
  .inputValidator((d: { token: string; id: string }) => ({ token: tok(d), id: String(d.id) }))
  .handler(({ data }) => call<ConversationDetail>(data.token, `/api/conversations/${encodeURIComponent(data.id)}`));
