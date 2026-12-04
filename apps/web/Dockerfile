# DEPLOY-1 — real production image: Vite production build served as static
# files behind nginx, which also reverse-proxies /api to the api service
# same-origin (no CORS, matching apps/web/src/lib/api.ts's own documented
# production shape: baseUrl="" == same-origin relative requests).
FROM node:22-slim AS build
WORKDIR /srv/tibyan
COPY package.json package-lock.json* tsconfig.base.json ./
COPY apps/web ./apps/web
COPY packages/schemas ./packages/schemas
# Root package.json's npm "workspaces" list also names apps/extension —
# npm's workspace resolution expects every listed workspace folder to
# exist, so its package.json (only, not its own node_modules/dist) is
# copied here too even though this image never builds it.
COPY apps/extension/package.json ./apps/extension/package.json
# `npm ci` (not `npm install`): installs EXACTLY what package-lock.json
# pins for the whole workspace graph — `npm install` was seen picking a
# different (incompatible) transitive @types/jest resolution than the
# already-verified-working local dev tree (doc/STATE.md's own "npm run
# build في apps/web نجح" note), breaking `tsc -b` only inside this fresh
# image. `npm ci` reproduces the exact, already-proven-good resolution.
RUN npm ci
RUN npm run build --workspace=@tibyan/web

FROM nginx:1.27-alpine
RUN useradd -m -u 1000 tibyan 2>/dev/null || true
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /srv/tibyan/apps/web/dist /usr/share/nginx/html
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
