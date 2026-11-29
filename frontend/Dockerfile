# A full frontend server is required: static-only hosting cannot proxy chat requests.
FROM oven/bun:1.3.3 AS bun

FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile
COPY . .

# Public authentication settings are compiled into the browser bundle.
# Never provide backend private keys as build arguments.
ARG VITE_CUSTOMER_SUPABASE_URL
ARG VITE_CUSTOMER_SUPABASE_ANON_KEY
ENV VITE_CUSTOMER_SUPABASE_URL=$VITE_CUSTOMER_SUPABASE_URL \
    VITE_CUSTOMER_SUPABASE_ANON_KEY=$VITE_CUSTOMER_SUPABASE_ANON_KEY
# Nitro supports this target outside Lovable; hosted previews keep their own target.
RUN NITRO_PRESET=node-server bun run build && test -f .output/server/index.mjs

FROM node:22-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    HOST=0.0.0.0 \
    PORT=3000 \
    NITRO_HOST=0.0.0.0 \
    NITRO_PORT=3000
COPY --from=build --chown=node:node /app/.output ./.output
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:3000/support').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", ".output/server/index.mjs"]