#!/usr/bin/env bash
set -euo pipefail

project=${1:-aurameme-d02-local}
port=${2:-18080}
if (( $# > 2 )) || [[ ! "$project" =~ ^[a-z0-9][a-z0-9_-]*$ || ! "$port" =~ ^[0-9]{1,5}$ ]] || (( 10#$port < 1 || 10#$port > 65535 )); then
    printf 'Usage: %s [compose-project] [loopback-port]\n' "$0" >&2
    exit 2
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
compose=(compose --ansi never -f "$root/compose.yaml" --env-file "$root/.env" -p "$project")

docker_bounded() {
    local status
    timeout --kill-after=5s 20s docker "$@" </dev/null && return 0
    status=$?
    if (( status == 124 || status == 137 )); then
        printf 'Docker %s timed out for project %s. Inspect its status before retrying.\n' "$1" "$project" >&2
    fi
    return "$status"
}

docker_bounded "${compose[@]}" config --quiet
for service in db backend frontend; do
    container=$(docker_bounded "${compose[@]}" ps --quiet "$service")
    state=$(docker_bounded inspect --format '{{.State.Health.Status}}' "$container")
    if [[ "$state" != healthy ]]; then
        printf '%s health is %s\n' "$service" "$state" >&2
        exit 1
    fi
    if [[ "$service" == db ]]; then
        database_container=$container
    fi
done

migration=$(docker_bounded "${compose[@]}" ps --all --quiet migrate)
test "$(docker_bounded inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$migration")" = 'exited 0'
revision=$(docker_bounded exec "$database_container" psql -XAt -v ON_ERROR_STOP=1 -U postgres -d aurameme_qa \
    -c 'SELECT version_num FROM alembic_version')
test -n "$revision"

origin="http://127.0.0.1:$port"
curl --noproxy '*' --fail --silent --show-error --max-time 8 "$origin/health" >/dev/null
curl --noproxy '*' --fail --silent --show-error --max-time 8 "$origin/api/v1/posts?page_size=1" >/dev/null
printf 'Compose %s healthy, migration %s, HTTP and API passed.\n' "$project" "$revision"
