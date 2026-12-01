#!/usr/bin/env bash
set -Eeuo pipefail
root=$(pwd)
suite="${1:-aurameme-ci-postgres:local}"
database=aurameme-ci-postgres-runtime:local
tag=$(openssl rand -hex 10)
db="aurameme-ci-pg-$tag"
label=io.aurameme.ci.pg
export POSTGRES_PASSWORD=$(openssl rand -hex 24)
password=$(openssl rand -hex 24)
export AURAMEME_DB_PASSWORD=$(openssl rand -hex 32)
id=$(docker run -d --rm --network none --name "$db" --label "$label=$tag" --tmpfs /var/lib/postgresql/data:rw,uid=70,gid=70,mode=0700 \
    -e POSTGRES_PASSWORD -e AURAMEME_DB_PASSWORD -e POSTGRES_DB=aurameme_qa \
    -e POSTGRES_INITDB_ARGS=--locale=C.UTF-8 "$database" -c listen_addresses=127.0.0.1)
cleanup() {
    if [[ $(docker inspect -f '{{index .Config.Labels "io.aurameme.ci.pg"}}' "$id" 2>/dev/null) == "$tag" ]]; then
        docker stop -t 5 "$id" >/dev/null
    fi
}
trap cleanup EXIT
for i in {1..60}; do
    docker exec "$id" pg_isready -q -h 127.0.0.1 && break
    sleep 0.5
done
docker exec "$id" pg_isready -q -h 127.0.0.1
docker exec -i "$id" psql -X -v ON_ERROR_STOP=1 -q -U postgres <<SQL
CREATE ROLE aurameme_test LOGIN PASSWORD '$password';
CREATE DATABASE aurameme_test OWNER aurameme_test;
CREATE DATABASE aurameme_dev OWNER aurameme_test;
SQL
export TEST_DATABASE_URL="postgresql+psycopg://aurameme_test:$password@127.0.0.1/aurameme_test"
export DATABASE_URL="postgresql+psycopg://aurameme_test:$password@127.0.0.1/aurameme_dev"
mounts=()
for path in backend/app backend/alembic backend/alembic.ini backend/tests docs/design scripts; do
    mounts+=(--mount "type=bind,source=$root/$path,target=/opt/aurameme/$path,readonly")
done
run() {
    docker run --rm --network "container:$id" --workdir /opt/aurameme/backend \
        "${mounts[@]}" -e PYTHONDONTWRITEBYTECODE=1 -e TEST_DATABASE_URL -e DATABASE_URL "$suite" "$@"
}
run python -m pytest -p no:cacheprovider -q tests/test_production.py
run alembic -x target=test upgrade head
# The Final Polish suite commits data in per-case clones. H01 requires its dedicated synthetic harness.
run python -m pytest -p no:cacheprovider -q -m integration --tb=short -ra \
    --ignore=tests/test_vault_acceptance_isolated.py \
    --ignore=tests/test_checkpoint3_khang_vault.py \
    --ignore=tests/test_h04_batch_interactions.py \
    --ignore=tests/test_h06_asset_lifecycle.py \
    --ignore=tests/test_h06_notification_search.py \
    --ignore=tests/test_h07_social_polish.py
