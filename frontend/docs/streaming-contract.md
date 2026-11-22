# Relay streaming integration

The frontend now consumes the implemented backend SSE endpoints using POST fetch and ReadableStream. Existing JSON endpoints remain available as a fallback. Backend availability and real authenticated flows must still be verified in your Docker environment.

## Requests

- `POST /api/conversations/stream`
- `POST /api/conversations/continue/stream`
- `Authorization: Bearer <the customer's own session.access_token>`
- `Accept: text/event-stream`
- Text-only: the same JSON fields as existing endpoints.
- With an image: the same multipart fields `message`, `image`, and `conversation_id` for continuation. Do not manually set multipart Content-Type; fetch supplies its boundary.
- Keep PNG/JPEG validation, 5 MB limit, ownership checks, and LangGraph interrupt/resume semantics identical to the existing APIs.

The browser uses POST fetch and a ReadableStream reader, not EventSource. A same-origin frontend server streaming route must forward the request to the configurable `SUPPORT_API_URL` inside Docker, forwarding only that customer's bearer token. Never expose Docker service names to the browser or attempt to stream through serialized server-function RPC.

## Response framing

Return `Content-Type: text/event-stream`, `Cache-Control: no-store`, and disable proxy buffering where relevant. UTF-8 SSE events use `event:` plus JSON `data:`, terminated by a blank line. Flush events as they arrive. Heartbeat comments such as `: keep-alive` are permitted.

| Event | JSON data consumed by the frontend | Meaning |
| --- | --- | --- |
| `conversation_started` | `{"conversation_id":"uuid"}` | Save a new conversation ID immediately, before the reply finishes. |
| `conversation_resumed` | `{"conversation_id":"uuid"}` | Confirm the same conversation on continuation. |
| `status` | `{"status":"processing"}` | Optional progress; do not display internal prompts, tool output, or image analysis. |
| `token` | `{"content":"Your order "}` | Append exactly as supplied, preserving spaces and newlines. Tokens may be partial words and must not be cumulative snapshots. |
| `input_required` | `{"conversation_id":"uuid","requires_input":true,"message":"Please provide your account identifier...","input_metadata":{"message":"Please provide your account identifier..."}}` | Save interrupt information separately; still send terminal `complete`. Without token text, finalize `message`, falling back to `input_metadata.message`. With token text, do not append the interrupt prompt. |
| `complete` | `{"status":"awaiting_input","requires_input":true}` | Ends this execution, not necessarily the conversation. Optional ID falls back to the captured/request ID; optional message overrides accumulated tokens without duplication. Optional metadata overrides interrupt metadata. `requires_input: true` preserves continuation even if graph execution status is `completed`; escalation still closes the chat. |
| `error` | `{"code":"assistant_unavailable","message":"Please try again.","retryable":true}` | Safe customer-facing error; terminal. Do not expose stack traces, tokens, internal prompts, or raw provider errors. |

Example:

```text
event: conversation_started
data: {"conversation_id":"example-id"}

event: token
data: {"content":"Your order "}

event: token
data: {"content":"has shipped."}

event: complete
data: {"conversation_id":"example-id","status":"awaiting_input","message":"Your order has shipped.","requires_input":true,"input_metadata":null}

```

## Lifecycle and failure handling

- Authenticate and validate uploads before opening the stream; use normal 401/403/422 responses for those failures.
- After streaming begins, finish with exactly one `complete` or `error`, then close. End-of-stream without either is interrupted, not successful.
- Do not emit `complete` merely because LangGraph pauses internally; emit it when the customer-facing turn is saved, including when waiting for customer input.
- No automatic retry or fallback POST after partial output: a request may already have created a conversation or advanced its state. Recover through conversation history; consider idempotency keys for safe future retries.
- Backend heartbeat/disconnect behavior and suitable proxy timeouts must be finalized when endpoints are implemented.
- Live tokens must come from the model/workflow, not by splitting a completed answer to simulate streaming.

## Frontend implementation and verification

`support-stream.ts` parses chunked UTF-8 SSE, including CRLF, multiline data and heartbeat comments, and normalizes events for `support-replies.ts`. `ChatPanel.tsx` displays one growing assistant row, saves IDs as soon as received, and allows repeated interrupt/resume requests. Partial replies stay visible on failure; the retry action restores saved history rather than replaying a POST when the conversation ID is known.

The browser sends JSON or FormData to `/api/support/stream` with its own Bearer token. `support-stream-proxy.ts` validates the message/upload and forwards to `SUPPORT_API_URL`, allowing FastAPI to enforce auth/ownership. It passes the successful ReadableStream through without buffering, sets no-store and X-Accel-Buffering headers, propagates cancellation, and limits each request to five minutes. Docker uses the existing frontend server image; no separate browser-visible backend URL is required.

JSON fallback occurs for HTTP 405/501, or a 404 explicitly identified by the backend JSON code `streaming_route_unavailable` and marked by the frontend proxy with `X-Relay-Stream-Unavailable: true`, before SSE begins. Generic `{"detail":"Not Found"}` and conversation/access-related 404s are preserved without fallback. The explicit code is an optional compatibility signal: if absent, a 404 is conservatively treated as an application error.

Authentication failures, server/network errors, malformed streams and partial output never trigger an automatic second POST. An EOF without a delimited `complete` event is treated as interrupted, including an EOF after `input_required` alone. Once an ID is known from the request or first ID-bearing event, any recognized event containing a different ID fails before updating chat state or saved references.

Automated tests use controlled streams, not live backend credentials. Remaining verification: run the frontend and backend on the shared Docker network, set `SUPPORT_API_URL`, ensure reverse proxies do not buffer events, and test real sign-in, text/image streams, two successive interruptions and history restoration. Backend error events should include a safe `message`; otherwise the frontend uses a generic interrupted-reply message.