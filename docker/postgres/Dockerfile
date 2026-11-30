# syntax=docker/dockerfile:1
FROM postgres:17
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
COPY --chmod=0644 init.sql /docker-entrypoint-initdb.d/10-aurameme.sql
