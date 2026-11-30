#!/bin/sh
set -eu

if [ "$(id -u)" != "$(id -u postgres)" ]; then
    echo 'The AuroraMeme database must start as postgres.' >&2
    exit 1
fi

# Reject old or unowned data before PostgreSQL can open it.
if [ ! -r "$PGDATA" ] || [ ! -w "$PGDATA" ] || [ ! -x "$PGDATA" ]; then
    echo 'PGDATA must be accessible to postgres. Use a new volume and a logical restore.' >&2
    exit 1
fi
if [ -n "$(ls -A "$PGDATA")" ] && {
    [ ! -r "$PGDATA/.aurameme-alpine17" ] || [ ! -r "$PGDATA/PG_VERSION" ] ||
        [ "$(cat "$PGDATA/PG_VERSION")" != 17 ]
}; then
    echo 'PGDATA has no supported Alpine layout. Use a new volume and a logical restore.' >&2
    exit 1
fi

password=${AURAMEME_DB_PASSWORD:-}
case "$password" in
    *[!0-9a-f]*) echo 'AURAMEME_DB_PASSWORD must be 64 lowercase hex characters.' >&2; exit 1 ;;
esac
if [ "${#password}" -ne 64 ]; then
    echo 'AURAMEME_DB_PASSWORD must be 64 lowercase hex characters.' >&2
    exit 1
fi

exec docker-entrypoint.sh "$@"
