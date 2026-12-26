# Production image: Next.js frontend (standalone output).
# Build context: frontend/
#
# Build arg API_URL is baked into the /api/backend/* rewrites; in the prod
# compose the backend is always http://backend:8000, whatever the domain is.

#------------------------------------------------------------------------------
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

#------------------------------------------------------------------------------
FROM node:22-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

ARG API_URL=http://backend:8000
ENV API_URL=$API_URL \
    NEXT_TELEMETRY_DISABLED=1

RUN npm run build

#------------------------------------------------------------------------------
FROM node:22-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production \
    PORT=3000 \
    HOSTNAME=0.0.0.0 \
    NEXT_TELEMETRY_DISABLED=1

RUN addgroup -S app && adduser -S app -G app

# why: the server writes its incremental cache into .next/cache at runtime, so
# the tree must belong to the unprivileged user.
RUN mkdir -p .next/cache && chown -R app:app .next

# why: standalone output does not bundle .next/static — it must be copied in by
# hand, otherwise static assets 404 in production.
COPY --from=builder --chown=app:app /app/.next/standalone ./
COPY --from=builder --chown=app:app /app/.next/static ./.next/static

USER app
EXPOSE 3000

CMD ["node", "server.js"]
