# syntax=docker/dockerfile:1
FROM postgres:17
COPY --chmod=0644 init.sql /docker-entrypoint-initdb.d/10-aurameme.sql
