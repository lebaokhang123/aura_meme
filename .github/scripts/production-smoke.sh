set -Eeuo pipefail
umask 077
w=$(mktemp -d)
project="aurameme-d03-proof-$$"
net="$project-db"
pg="$project-pg"
dc(){ docker compose --env-file "$w/run.env" -f compose.production.yaml -p "$project" "$@"; }
cleanup(){
  if [[ -r "$w/run.env" ]]; then dc down --volumes >/dev/null || true; fi
  docker rm -f "$pg" >/dev/null 2>&1 || true
  docker network rm "$net" >/dev/null 2>&1 || true
  if [[ "$w" == /tmp/tmp.* ]]; then rm -rf -- "$w"; fi
}
trap cleanup EXIT
docker network create --internal "$net" >/dev/null
export POSTGRES_PASSWORD=$(openssl rand -hex 32)
pg_app=$(openssl rand -hex 32)
pg_migrate=$(openssl rand -hex 32)
export AURAMEME_DB_PASSWORD=$(openssl rand -hex 32)
docker run -d --name "$pg" --network "$net" --network-alias database \
  --tmpfs /var/lib/postgresql/data:rw,uid=70,gid=70,mode=0700 \
  -e POSTGRES_PASSWORD -e AURAMEME_DB_PASSWORD -e POSTGRES_DB=aurameme_qa \
  -e POSTGRES_INITDB_ARGS=--locale=C.UTF-8 aurameme-ci-postgres-runtime:local >/dev/null
for i in {1..40}; do
  if docker exec "$pg" pg_isready -q -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec -i "$pg" psql -X -v ON_ERROR_STOP=1 -U postgres <<SQL
CREATE ROLE aurameme_migrator LOGIN PASSWORD '$pg_migrate';
CREATE ROLE aurameme_app LOGIN PASSWORD '$pg_app';
CREATE DATABASE aurameme_prod OWNER aurameme_migrator;
REVOKE ALL ON DATABASE aurameme_prod FROM PUBLIC;
GRANT CONNECT ON DATABASE aurameme_prod TO aurameme_app;
\connect aurameme_prod
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE aurameme_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO aurameme_app;
SQL
printf 'postgresql+psycopg://aurameme_app:%s@database/aurameme_prod\n' "$pg_app" >"$w/database_url"
printf 'postgresql+psycopg://aurameme_migrator:%s@database/aurameme_prod\n' "$pg_migrate" >"$w/migration_db_url"
openssl rand -hex 32 >"$w/auth_signing_key"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=aurameme.test -addext subjectAltName=DNS:aurameme.test -keyout "$w/tls_key" -out "$w/tls_certificate" 2>/dev/null
chmod 0644 "$w/tls_certificate"
chmod 0400 "$w/database_url" "$w/migration_db_url" "$w/auth_signing_key" "$w/tls_key"
# Use an isolated local helper to set the numeric service owners on synthetic files.
docker run --rm --user 0:0 --network none --mount "type=bind,source=$w,target=/proof" --entrypoint sh aurameme-d03-backend:local -ec 'chown 10001:10001 /proof/database_url /proof/migration_db_url /proof/auth_signing_key; chown 101:101 /proof/tls_key' >/dev/null
cat >"$w/run.env" <<ENV
AURAMEME_PUBLIC_ORIGIN=https://aurameme.test:18443
AURAMEME_HTTPS_PORT=18443
AURAMEME_DB_NETWORK=$net
AURAMEME_SECRETS_DIR=$w
ENV
dc config --quiet
if dc run --rm --no-deps -T migrate alembic -x target=production upgrade head </dev/null >"$w/rejected" 2>&1; then exit 12; fi
grep -F 'confirm=aurameme_prod' "$w/rejected" >/dev/null
dc run --rm --no-deps -T migrate </dev/null
docker exec "$pg" psql -X -U postgres -d aurameme_prod -v ON_ERROR_STOP=1 -c 'REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM aurameme_app;'
expected=$(printf '%s\n' 'aurameme_prod|aurameme_migrator' 'aurameme_app|f|f|f|f|f' 'aurameme_migrator|f|f|f|f|f')
identity=$(docker exec -i "$pg" psql -XAt -v ON_ERROR_STOP=1 -U postgres -d aurameme_prod <<'SQL'
SELECT current_database(), pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database();
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls
FROM pg_roles WHERE rolname IN ('aurameme_app','aurameme_migrator') ORDER BY rolname;
SQL
)
test "$identity" = "$expected"
test "$(docker exec "$pg" psql -XAt -v ON_ERROR_STOP=1 -U postgres -d aurameme_prod -c "SELECT has_schema_privilege('aurameme_app','public','CREATE'), has_schema_privilege('aurameme_migrator','public','CREATE'), has_table_privilege('aurameme_app','alembic_version','SELECT'), has_table_privilege('aurameme_app','alembic_version','INSERT'), has_table_privilege('aurameme_app','alembic_version','UPDATE'), has_table_privilege('aurameme_app','alembic_version','DELETE'), has_table_privilege('aurameme_app','users','INSERT');")" = 'f|t|t|f|f|f|t'
echo 'Production grants and alembic_version protection PASS'
dc up -d --no-build --wait --wait-timeout 65
request(){ curl --noproxy '*' --silent --show-error --max-time 9 --cacert "$w/tls_certificate" --resolve aurameme.test:18443:127.0.0.1 "$@"; }
test "$(request https://aurameme.test:18443/ready)" = '{"status":"ready"}'
request --fail https://aurameme.test:18443/api/v1/posts?page_size=1 >/dev/null
request --fail -D "$w/headers" -o /dev/null https://aurameme.test:18443/api/v1/auth/csrf
grep -Eiq '^set-cookie: __Host-am_pre=.*secure' "$w/headers"
grep -Eiq '^strict-transport-security:' "$w/headers"
test "$(request -o /dev/null -w '%{http_code}' -H 'Host: rejected.test' https://aurameme.test:18443/api/v1/auth/csrf)" = 403
test "$(request -o /dev/null -w '%{http_code}' -X POST -H 'Origin: https://rejected.test' -H 'Content-Type: application/json' -d '{"email":"synthetic@example.com","password":"synthetic-integration"}' https://aurameme.test:18443/api/v1/auth/login)" = 403
id=$(dc ps -q backend)
docker exec "$id" python -c 'import urllib.request,urllib.error
q=urllib.request.Request("http://127.0.0.1:8000/api/v1/auth/csrf",headers={"Host":"aurameme.test:18443","X-Forwarded-Proto":"https"})
try: urllib.request.urlopen(q,timeout=4)
except urllib.error.HTTPError as error: assert error.code==403
else: raise AssertionError("Untrusted forwarded protocol accepted")'
docker exec "$id" python -c 'from sqlalchemy.orm import Session
from app.auth_schemas import RegisterInput
from app.bootstrap_admin import bootstrap
from app.config import ConfigurationError
from app.db import create_db_engine
from app.production import database_settings, production_auth, public_origin
from app.security import AuthRuntime
engine=create_db_engine(database_settings())
account=RegisterInput(username="synthetic_founder",email="synthetic@example.com",display_name="Synthetic",password="Synthetic-Integration-Only")
encoded=AuthRuntime(production_auth(public_origin())).hasher.hash(account.password.get_secret_value())
with Session(engine) as s,s.begin(): bootstrap(s,account,encoded)
try:
    with Session(engine) as s,s.begin(): bootstrap(s,account,encoded)
except ConfigurationError as error: assert "already exists" in str(error)
else: raise AssertionError("Repeated bootstrap was allowed")
'
# Exercise live HTTPS against the app and record synthetic data to restore.
base=https://aurameme.test:18443
request --fail "$base/" -o "$w/page.html"
grep -F 'id="root"' "$w/page.html" >/dev/null
request --fail "$base/explore" -o "$w/explore.html"
grep -F 'id="root"' "$w/explore.html" >/dev/null
csrf() {
  request --fail --cookie "$w/cookies" --cookie-jar "$w/cookies" "$base/api/v1/auth/csrf" |
    jq -er '.csrf_token'
}
mutation() {
  local token
  token=$(csrf)
  request --fail --cookie "$w/cookies" --cookie-jar "$w/cookies" \
    -H "Origin: $base" -H "X-CSRF-Token: $token" "$@"
}
touch "$w/cookies"
mutation -H 'Content-Type: application/json' \
  -d '{"email":"synthetic@example.com","password":"Synthetic-Integration-Only"}' "$base/api/v1/auth/login" |
  jq -e '.username=="synthetic_founder"' >/dev/null
category=$(mutation -H 'Content-Type: application/json' -d '{"name":"Release rehearsal","slug":"release-proof"}' \
  "$base/api/v1/admin/categories" | jq -er '.id')
docker exec "$id" python -c 'from PIL import Image; import sys; Image.new("RGB",(16,16),"navy").save(sys.stdout.buffer,"PNG")' > "$w/test.png"
media=$(mutation -F "file=@$w/test.png;type=image/png" "$base/api/v1/media" | jq -er '.id')
post=$(jq -nc --arg category "$category" --arg media "$media" \
  '{title:"Release rehearsal",content:"Synthetic restore proof",category_id:$category,media_id:$media,status:"published"}' |
  mutation -H 'Content-Type: application/json' --data-binary @- "$base/api/v1/posts" | jq -er '.id')
public_post="$base/api/v1/posts/$post"
media_url=$(request --fail "$public_post" | jq -er '.media_url | select(startswith("/api/v1/media/"))')
request --fail "$base$media_url" -o "$w/served.png"
media_sha=$(sha256sum "$w/served.png" | cut -d' ' -f1)
echo 'Release HTTPS, SPA fallback, login/CSRF, admin category, publish and public image PASS'

# Restore on a different database inside this disposable cluster.
snapshot() {
  docker exec "$pg" psql -XAt -v ON_ERROR_STOP=1 -U postgres -d "$1" -c \
    "SELECT version_num FROM alembic_version;
     SELECT count(*) FROM users WHERE username='synthetic_founder';
     SELECT count(*) FROM posts WHERE title='Release rehearsal' AND status='published';
     SELECT count(*) FROM media_uploads WHERE status='ready';"
}
before=$(snapshot aurameme_prod)
test "$(tail -n 3 <<<"$before")" = "$(printf '%s\n' 1 1 1)"
docker exec "$pg" pg_dump -Fc --no-owner --no-acl -U postgres aurameme_prod > "$w/release.dump"
docker exec "$pg" createdb -U postgres -O aurameme_migrator -T template0 aurameme_release_restore
docker exec -i "$pg" pg_restore --exit-on-error --single-transaction --no-owner --no-acl \
  --role=aurameme_migrator -U postgres -d aurameme_release_restore < "$w/release.dump"
test "$(snapshot aurameme_release_restore)" = "$before"

docker exec "$id" sh -ec 'printf "Synthetic catalog volume proof\n" > /var/lib/aurameme/catalog/release-proof.txt'
catalog_sha=$(docker exec "$id" sha256sum /var/lib/aurameme/catalog/release-proof.txt | cut -d' ' -f1)
storage_checksums='find media catalog -type f -exec sha256sum {} + | sort'
original=$(docker exec "$id" sh -ec "cd /var/lib/aurameme; $storage_checksums")
test "$(wc -l <<<"$original")" -eq 2
docker exec "$id" tar -C /var/lib/aurameme -cf - media catalog > "$w/release-storage.tar"
sha256sum "$w/release.dump" "$w/release-storage.tar"
restored=$(docker run --rm -i --network none \
  --tmpfs /var/lib/aurameme/media:rw,uid=10001,gid=10001,mode=0700 \
  --tmpfs /var/lib/aurameme/catalog:rw,uid=10001,gid=10001,mode=0700 \
  --entrypoint sh aurameme-d03-backend:local -ec "cd /var/lib/aurameme; tar -xf -; $storage_checksums" \
  < "$w/release-storage.tar")
test "$restored" = "$original" || { echo "Restored media/catalog checksum mismatch" >&2; exit 1; }
echo 'Release logical PostgreSQL and media/catalog restore PASS'

dc restart backend frontend
dc up -d --no-build --wait --wait-timeout 65
request --fail "$public_post" | jq -e '.title=="Release rehearsal"' >/dev/null
request --fail "$base$media_url" -o "$w/restarted.png"
test "$(sha256sum "$w/restarted.png" | cut -d' ' -f1)" = "$media_sha"
test "$(docker exec "$(dc ps -q backend)" sha256sum /var/lib/aurameme/catalog/release-proof.txt | cut -d' ' -f1)" = "$catalog_sha"
echo 'Release post and media/catalog persistence across restart PASS'

docker stop "$pg" >/dev/null
test "$(request https://aurameme.test:18443/health)" = '{"status":"ok"}'
test "$(request -o /dev/null -w '%{http_code}' https://aurameme.test:18443/ready)" = 503
echo 'D03 production smoke PASS: guarded migration, HTTPS, cookie, origin, trusted proxy, founder and readiness outage'
