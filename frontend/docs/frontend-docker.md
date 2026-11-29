# Relay frontend Docker setup

This setup runs the **frontend server**, including its authenticated streaming chat proxy. It does not run or change the Python backend or provision a database. Authentication, PostgreSQL, Storage, Azure, and email services remain externally managed.

## Start with your backend container

The frontend and backend must share a Docker network. The backend should listen on `0.0.0.0:8081` and have the network name/alias `backend`, unless you change `SUPPORT_API_URL`.

```sh
cp .env.example .env.local
docker network create relay
docker compose --env-file .env.local -f compose.frontend.yml up --build -d
```

If the network already exists, skip its creation. Open `http://localhost:3000/support`. Start your separately managed backend on the same external `relay` network. The supplied Compose file intentionally defines only the requested frontend service.

To join the network from your backend Compose file, add the existing external network declaration and attach `backend` to it:

```yaml
services:
  backend:
    # Keep your existing build, command, environment and volumes.
    networks:
      - relay

networks:
  relay:
    external: true
    name: relay
```

If you already have a shared Compose file, copy its frontend service from `compose.frontend.yml` into it, attach both services to the same network, and keep your backend configuration intact. Avoid opening the backend port publicly when only the frontend needs it.

## Environment variables

| Name | When supplied | Purpose |
| --- | --- | --- |
| `SUPPORT_API_URL` | Container runtime | Backend base URL, e.g. `http://backend:8081`. Read server-side per request; never hardcoded in the browser. |
| `VITE_CUSTOMER_SUPABASE_URL` | Image build | Public customer sign-in project URL. Must match FastAPI's auth project. |
| `VITE_CUSTOMER_SUPABASE_ANON_KEY` | Image build | Public customer sign-in key; a publishable key is also supported. Not a service-role key. |
| `FRONTEND_PORT` | Compose configuration | Host port, defaults to `3000`. |
| `RELAY_DOCKER_NETWORK` | Compose configuration | Shared external network name, defaults to `relay`. |

`.env.example` contains the current **public** sign-in defaults and the proposed Docker backend address. Copy it to the Git-ignored `.env.local`; never commit private configuration. The Docker build excludes local environment files, credentials and repository metadata.

Changing sign-in variables requires rebuilding the image. Changing only `SUPPORT_API_URL` requires recreating the frontend container, not rebuilding its image:

```sh
docker compose --env-file .env.local -f compose.frontend.yml up -d --force-recreate
```

Private Azure, database, Storage service-role, and email credentials belong in the **backend** environment, never the frontend image or `VITE_*` variables. Each chat call forwards the customer's individual access token; there is no static support key.

## Local development without Docker

Use the same public sign-in variables in `.env.local`, but set `SUPPORT_API_URL` to the backend address reachable from the frontend's local server, for example `http://127.0.0.1:8081`.

```sh
bun install --frozen-lockfile
# Plain Node/Vite needs server-side variables exported into the process.
# This assumes .env.local contains simple trusted NAME=value lines as in the example.
set -a
. ./.env.local
set +a
bun run dev
```

The browser calls the frontend's same-origin server functions, not `backend:8081`; no separate browser-facing chat API URL is needed. Existing FastAPI CORS settings therefore do not affect these proxy calls. Customer sign-in still goes directly to the managed authentication service. Allow your local/published frontend URL in that service's confirmation redirect settings when required by your sign-up configuration; those hosted settings have not been verified here.

## Production image

`Dockerfile` uses Node 22, installs locked dependencies with Bun, builds Nitro's `node-server` output, and runs `.output/server/index.mjs` as a non-root user. The final image includes the production output only. The existing Lovable hosting target is unchanged. A static nginx-only image would not work because chat calls need the frontend server.

The frontend health check verifies `/support` returns HTTP success, not backend health or a signed-in chat. Check the backend separately:

```sh
docker compose --env-file .env.local -f compose.frontend.yml logs frontend
docker compose --env-file .env.local -f compose.frontend.yml exec frontend node -e "fetch(process.env.SUPPORT_API_URL + '/health').then(async r => console.log(r.status, await r.text())).catch(() => process.exit(1))"
```

## Verification status and checklist

Frontend automated tests cover JSON/multipart fields, image-only messages, exact 5 MB uploads, 500-character validation, terminal conversations, per-user saved references, restore retry, and signed image display/refresh. UI integration tests use controlled backend responses, not a live backend session.

Docker isn't available in the Lovable sandbox, so the production image build/start is **not verified here**. Run the Compose command above locally, then verify:

1. `/support` loads and customer sign-in succeeds against the same auth project as FastAPI.
2. Start and continue a text conversation while it is `awaiting_input`.
3. Send PNG/JPEG with text and with no text.
4. Reload to restore messages and signed images; expired images can request fresh URLs.
5. Completed/escalated conversations offer a new chat rather than an invalid continuation.
6. Sign in as a different customer and confirm private conversations remain inaccessible.

SSE is enabled for the backend's streaming endpoints. JSON fallback is used for HTTP 405/501 or a 404 with the explicit backend JSON code `streaming_route_unavailable`, before a stream starts. Conversation-related and ambiguous 404s do not fall back. Any reverse proxy must disable SSE buffering and allow long-lived responses; the frontend proxy has a five-minute request limit and forwards browser cancellation. Verify tokens appear incrementally, then continue twice after `input_required`, including an interrupt-only prompt without tokens. Admin pages remain on sample data as agreed.

## Backend observations (no Python changes made)

- Signed image restoration already exists in the uploaded `get_conversation_detail()` implementation; URLs expire after one hour and can be regenerated by another history read.
- `langchain-openai` is imported by the backend but absent from its requirements; address this before building the backend image.
- Chat routes currently call blocking image/workflow functions inside async handlers; account for concurrency when containerizing and adding streaming.
- Azure uses `DefaultAzureCredential`; configure a suitable non-interactive identity for Docker rather than relying on a host's interactive Azure login.
- Gmail escalation may start an interactive authorization flow if credentials are unavailable; provision its backend credentials securely before testing escalations.