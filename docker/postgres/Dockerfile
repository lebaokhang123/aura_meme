# syntax=docker/dockerfile:1
FROM docker.io/library/postgres:17.12-alpine3.24@sha256:f9cf3e1f0066f0eb0c48707d864f0ac5941e9ff454a072077d97a4d278d07d73

# The AuroraMeme entrypoint starts directly as postgres and refuses root.
# Discard the upstream root-to-postgres helper, which that path cannot use.
RUN apk upgrade --no-cache && rm /usr/local/bin/gosu
COPY --chmod=0644 init.sql /docker-entrypoint-initdb.d/10-aurameme.sql
COPY --chmod=0755 entrypoint.sh /usr/local/bin/aurameme-postgres-entrypoint
COPY --chmod=0755 record-layout.sh /docker-entrypoint-initdb.d/90-record-layout.sh

USER postgres
ENTRYPOINT ["aurameme-postgres-entrypoint"]
CMD ["postgres"]
