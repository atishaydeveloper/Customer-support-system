# Connect the customer chat to the Crackers Support API

## What your API gives us
- `POST /api/conversations` – start a chat with the first message
- `POST /api/conversations/continue` – send the next message
- `GET /api/conversations` – list past chats
- `GET /api/conversations/{id}` – reload one chat
- `GET /health` – check the backend is up
- Protected by the "Authorize" key

## What changes for customers
1. The first message starts a real conversation; later messages continue it.
2. Replies come from your backend instead of sample text. Simple replies show as text. Replies with fixes, sources or follow-up questions keep using the current answer cards, filled from your fields.
3. The chat remembers the conversation: after a page reload, the same chat comes back.
4. A "New chat" button starts fresh.
5. A friendly message appears if the backend is slow, down or returns an error, with a "Try again" button.
6. While waiting, the "Thinking…" indicator stays; the fake staged steps are removed.
7. Screenshot button and escalation card stay hidden until your backend supports them. The company stays fixed to the one your backend serves.
8. The admin console stays on sample data in this phase.

## What I need from you
- The full `/openapi.json` file (the page you pasted has the field lists collapsed). I need the exact fields of `StartConversationRequest`, `ContinueConversationRequest`, `ChatResponse` and `ConversationDetailResponse`.
- The auth type (header name, e.g. `X-API-Key`, or bearer token). You will enter the key in a secure field, not the chat.
- The public tunnel address once it is running (ngrok or Cloudflare Tunnel).

## Technical details
- Secrets: `SUPPORT_API_URL`, `SUPPORT_API_KEY`, server-only.
- New `src/lib/support-api.functions.ts`: `createServerFn` wrappers (`startConversation`, `continueConversation`, `getConversation`, `checkHealth`) that call the backend with the key, a 60s timeout, and map validation (422) and other errors to readable messages. Browser never sees the key, so CORS is not involved.
- Response mapping in `src/lib/support-api.ts` (pure function: `ChatResponse` -> chat message types), with a vitest test using one real sample reply.
- `ChatPanel.tsx`: replace the scripted turn logic with calls to the server functions; store `conversation_id` in localStorage and restore via `getConversation` on mount; error + retry state.
- Verify end to end through the tunnel with Playwright: start, continue, reload restores history.
