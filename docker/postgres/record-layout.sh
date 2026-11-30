#!/bin/sh
set -eu

# The upstream entrypoint calls this after the init SQL succeeded on a new cluster.
touch "$PGDATA/.aurameme-alpine17"
