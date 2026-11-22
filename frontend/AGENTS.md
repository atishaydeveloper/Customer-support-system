<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.

## What Lovable manages

Rules outside this block are the project's own. Change the pieces below in
Lovable, not by hand. With the [Lovable MCP](https://mcp.lovable.dev)
connected, `send_message` asks Lovable to do it; otherwise ask the user to
use the editor.

- **Database.** Do not add or edit `supabase/migrations/` or `drizzle/`.
  Ask Lovable to change the schema.
- **Generated files.** Do not edit a file whose header says it is automatically
  generated.
- **AI gateway.** Keep model calls on Lovable's gateway, and keep
  `LOVABLE_API_KEY` out of browser code.
- **Connectors.** Lovable provides native connectors. `list_connectors` shows
  which are enabled; `add_connector` only returns the dashboard link. When a
  connector is enabled, calls go through the connector gateway and need
  `LOVABLE_API_KEY`. When Lovable does not provide one, users can bring their
  own key and store it in Secrets.
- **Secrets.** Lovable manages them. Do not put secret values in the repo.
<!-- LOVABLE:END -->

## Project rules
- UI currently runs on sample data in `src/lib/mock-data.ts` shaped like the Python LangGraph state; swap in real API calls there when integrating the backend.
- Company-specific text in agent prompts uses `{{company_name}}`, `{{company_domain}}`, `{{support_email}}` placeholders, so switching company never needs prompt rewrites.
- Customer chat uses the same-origin `/api/support/stream` HTTP proxy for SSE and `support-api.functions.ts` for history/JSON fallback, forwarding each customer's own token; FastAPI validates authentication and ownership before returning private data.
- Normalize SSE in `support-stream.ts` and `support-replies.ts`, finalizing interrupt prompts only without token text and rejecting conflicting IDs before yielding; use 404 fallback only for an explicit backend `streaming_route_unavailable` code marked by the proxy, because application 404s and replayed turns must not advance state again.
- Build Docker with Nitro's `node-server` preset and run its production server output, not a static-only host, because existing chat server functions must remain available; keep Lovable's default target unchanged.
- Share validation and JSON/multipart construction in `support-request.ts` so frontend proxy requests obey the same FastAPI upload and message contract.
- Scope saved conversation references by customer ID, preserve them on transient restore failures, and only allow continuation for `awaiting_input`, because the backend enforces ownership and LangGraph interrupt/resume state.
- Validate continuation fallback IDs before yielding replies and history IDs before displaying messages; preserve the original conversation on mismatch so responses never become associated with another case.
