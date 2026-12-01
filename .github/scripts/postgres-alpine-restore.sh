#!/usr/bin/env bash
# Exercise a logical move between fresh clusters. Neither cluster publishes a port.
set -Eeuo pipefail
umask 077
baseline=docker.io/library/postgres:17.12-trixie@sha256:97fb53376be3e4fb1a8a61421daa69dcc3bf2fa39bda3259f5245f9a455af1a9
candidate=aurameme-ci-postgres-runtime:local
backend=aurameme-d03-backend:local
work=$(mktemp -d)
source_id=
target_id=
cleanup() {
    for id in "$target_id" "$source_id"; do
        if [[ -n "$id" ]]; then docker stop "$id" >/dev/null 2>&1 || true; fi
    done
    rm -f -- "$work/qa.dump" "$work/rejected"
    rmdir -- "$work"
}
trap cleanup EXIT
export POSTGRES_PASSWORD=$(openssl rand -hex 32)
export AURAMEME_DB_PASSWORD=$(openssl rand -hex 32)
export DATABASE_URL="postgresql+psycopg://aurameme:$AURAMEME_DB_PASSWORD@127.0.0.1:5432/aurameme_qa"

start_cluster() {
    docker run --detach --rm --network none --cap-drop ALL \
        --security-opt no-new-privileges --env POSTGRES_PASSWORD --env AURAMEME_DB_PASSWORD \
        --env POSTGRES_DB=aurameme_qa "$@"
}
wait_for_postgres() {
    for attempt in {1..40}; do
        if docker exec "$1" pg_isready -q -h 127.0.0.1; then return; fi
        sleep 0.5
    done
    docker logs "$1" >&2
    return 1
}
sql() {
    local id=$1
    shift
    docker exec -i "$id" psql -XAt -U postgres -d aurameme_qa -v ON_ERROR_STOP=1 "$@"
}
migrate() {
    docker run --rm --network "container:$1" -e DATABASE_URL "$backend" \
        alembic -x target=qa upgrade head
}
snapshot() {
    sql "$1" -c 'SELECT version_num FROM alembic_version;
        SELECT count(*), string_agg(label, $$|$$ ORDER BY label COLLATE "vi-x-icu") FROM d04_locale_probe;'
}

source_id=$(docker run --detach --rm --network none --env POSTGRES_PASSWORD \
    --env POSTGRES_DB=aurameme_qa "$baseline")
target_id=$(start_cluster --env POSTGRES_INITDB_ARGS=--locale=C.UTF-8 "$candidate")
wait_for_postgres "$source_id"
wait_for_postgres "$target_id"
sql "$source_id" <<SQL
CREATE ROLE aurameme LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD '$AURAMEME_DB_PASSWORD';
ALTER DATABASE aurameme_qa OWNER TO aurameme;
SQL
migrate "$source_id"
sql "$source_id" <<'SQL'
SET ROLE aurameme;
CREATE TABLE d04_locale_probe (label text PRIMARY KEY);
INSERT INTO d04_locale_probe VALUES ('a'), ('á'), ('ă'), ('â'), ('d'), ('đ'), ('ê');
SQL
before=$(snapshot "$source_id")
target_locale=$(sql "$target_id" -c "SELECT pg_encoding_to_char(encoding), datcollate, datctype FROM pg_database WHERE datname=current_database();")
echo "Target database encoding and locale: $target_locale"
[[ "$target_locale" =~ ^UTF8\|C(\.UTF-8|\.utf8)?\|C(\.UTF-8|\.utf8)?$ ]]
docker exec "$source_id" pg_dump -Fc --no-owner --no-acl -U postgres aurameme_qa > "$work/qa.dump"
sha256sum "$work/qa.dump"
docker exec -i "$target_id" pg_restore --exit-on-error --single-transaction --no-owner --no-acl \
    --role=aurameme -U postgres -d aurameme_qa < "$work/qa.dump"
migrate "$target_id"
docker restart "$target_id" >/dev/null
wait_for_postgres "$target_id"
test "$(snapshot "$target_id")" = "$before"
test "$(sql "$target_id" -c "SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid='d04_locale_probe'::regclass")" = aurameme
test "$(docker exec "$target_id" id -un)" = postgres

# Use a brand-new scratch volume with a synthetic unmarked layout, never a real PGDATA.
if docker run --rm --network none --entrypoint sh -e AURAMEME_DB_PASSWORD "$candidate" \
    -ec 'printf "17\n" > "$PGDATA/PG_VERSION"; exec aurameme-postgres-entrypoint postgres' \
    > "$work/rejected" 2>&1; then
    echo 'Unexpected acceptance of an unmarked PGDATA.' >&2
    exit 1
fi
grep -F 'PGDATA has no supported Alpine layout' "$work/rejected"
echo 'Debian to Alpine logical restore, UTF-8 and ICU sorting, Alembic, ownership and restart PASS'
