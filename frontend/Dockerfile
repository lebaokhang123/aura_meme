# syntax=docker/dockerfile:1
FROM node:24.15.0-bookworm-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY index.html vite.config.js ./
COPY src ./src
COPY public ./public
RUN npm run build

FROM build AS production-build
COPY scripts/production-tailwind.mjs ./scripts/
RUN node scripts/production-tailwind.mjs

FROM nginxinc/nginx-unprivileged:stable-alpine AS assets
USER root
RUN apk upgrade --no-cache
USER 101
COPY --from=build --chmod=u=rwX,go=rX /app/dist/ /usr/share/nginx/html/

EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["wget", "-qO", "/dev/null", "http://127.0.0.1:8080/healthz"]

FROM assets AS production
COPY --from=production-build --chmod=u=rwX,go=rX /app/dist/ /usr/share/nginx/html/
COPY --chmod=0644 docker/nginx.production.conf /etc/nginx/conf.d/default.conf
EXPOSE 8443

FROM assets AS local
COPY --chmod=0644 docker/nginx.conf /etc/nginx/conf.d/default.conf
