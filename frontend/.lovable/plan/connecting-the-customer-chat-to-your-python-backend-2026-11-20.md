# Connecting the customer chat to your Python backend

## What I need from you

**1. Where the backend lives**
- Backend URL for testing (for example `https://api.yourcompany.com`). It must be reachable from the internet; `localhost` will not work from the app. For local testing, use a tunnel such as ngrok or Cloudflare Tunnel.
- Backend URL for production, if it is different.

**2. How the app proves it is allowed to call the backend**
- The authentication method: an API key in a header (for example `X-API-Key`), a bearer token, or none.
- The key value. You will enter it into a secure secret field, not into the chat. It stays on the server and is never sent to the customer's browser.

**3. The chat endpoint**
- The path and method (for example `POST /chat`).
- An example request body: message text, conversation/thread id, customer email or name, company id.
- An example response body: reply text, plus any of these if they exist: follow-up questions, suggested fixes, source documents, escalation status, ticket id, case summary.
- Whether replies arrive all at once or word by word (streaming / SSE).
- How long a reply typically takes. This sets the timeout.

**4. Conversations and memory**
- Who creates the conversation id, the app or the backend.
- Whether LangGraph keeps the history by thread id, or whether the app must send the whole history each time.
- Whether there is an endpoint to load an earlier conversation (for example `GET /conversations/{id}`).

**5. Screenshots and attachments**
- Whether the chat accepts images, and in what form: file upload (multipart), base64, or a link.
- Size and file-type limits.

**6. Escalation**
- How the response shows that a case was escalated (field name and values).
- Anything the customer should see when that happens, such as a ticket number or an email confirmation.

**7. Companies**
- Whether one backend serves several companies, and how the company is identified (id in the body, header, or subdomain).

**8. Errors**
- What an error response looks like, so the chat can show a friendly message.

**9. Browser access (CORS)**
- Nothing to set up. The app calls your backend from its own server, so you do not need to allow the app's address in CORS.

## What I will build once I have this
1. Save the backend URL and key as secure server-side settings.
2. Add one server-side step that forwards chat messages and screenshots to your backend and returns its reply.
3. Replace the sample replies in the support page and chat bubble with real ones. Keep follow-up questions, suggested-fix cards, sources and escalation notices, mapped from your response fields.
4. Add loading, timeout and error states, plus word-by-word display if your backend streams.
5. Test a full conversation end to end against your backend.

## Easiest way to share it
Paste your FastAPI/Flask route code, or open `/docs` (the OpenAPI page) on your backend and share that JSON, together with one real request/response example.
