#!/usr/bin/env bash
# Entirely disposable Compose project. Existing containers, images, and volumes are untouched.
set -Eeuo pipefail
umask 077
root=$(pwd)
work=$(mktemp -d)
project=aurameme-monitor-check-$(openssl rand -hex 6)
envfile="$work/.env"
override="$work/images.yaml"

dc() {
    docker compose --env-file "$envfile" -f compose.yaml -f compose.monitoring.yaml \
        -f "$override" -p "$project" "$@"
}
cleanup() {
    code=$?
    if [[ $code != 0 ]]; then dc ps -a >&2 || true; fi
    if [[ -s "$envfile" && -s "$override" ]]; then dc down --volumes >/dev/null || true; fi
    rm -f -- "$work"/{.env,images.yaml,metrics_token,grafana_password,postgres_monitor_password,netrc,headers}
    rmdir -- "$work"
}
trap cleanup EXIT
trap 'echo "Monitoring smoke failed at line $LINENO" >&2' ERR

export AURAMEME_MONITOR_DB_PASSWORD=$(openssl rand -hex 32)
printf '%s\n' "$AURAMEME_MONITOR_DB_PASSWORD" > "$work/postgres_monitor_password"
openssl rand -hex 32 > "$work/metrics_token"
openssl rand -hex 32 > "$work/grafana_password"
chmod 0444 "$work"/{metrics_token,grafana_password,postgres_monitor_password}
printf 'machine 127.0.0.1 login admin password %s\n' "$(cat "$work/grafana_password")" > "$work/netrc"

cat > "$envfile" <<ENV
AURAMEME_POSTGRES_PASSWORD=$(openssl rand -hex 32)
AURAMEME_DB_PASSWORD=$(openssl rand -hex 32)
AURAMEME_SIGNING_KEY=$(openssl rand -hex 32)
AURAMEME_MONITOR_SECRETS_DIR=$work
ENV
cat > "$override" <<YAML
services:
  db:
    image: ${D05_DATABASE_IMAGE:-aurameme-ci-postgres-runtime:local}
  backend:
    image: ${D05_BACKEND_IMAGE:-aurameme-d03-backend:local}
  migrate:
    image: ${D05_BACKEND_IMAGE:-aurameme-d03-backend:local}
  service-probes:
    image: ${D05_BACKEND_IMAGE:-aurameme-d03-backend:local}
  frontend:
    image: ${D05_FRONTEND_IMAGE:-aurameme-d05-frontend:local}
    ports: !override
      - {target: 8080, published: "0", host_ip: 127.0.0.1}
  prometheus:
    ports: !override
      - {target: 9090, published: "0", host_ip: 127.0.0.1}
  grafana:
    ports: !override
      - {target: 3000, published: "0", host_ip: 127.0.0.1}
YAML

fetch() { curl --fail --silent --show-error --max-time 5 "$@"; }
query() { fetch --get --data-urlencode "query=$1" "${@:2}" "$prom/api/v1/query"; }
wait_until() {
    local seconds=$1
    shift
    local until=$((SECONDS + seconds))
    while ! "$@" 2>/dev/null; do
        if (( SECONDS >= until )); then echo "Timed out waiting for $1" >&2; return 1; fi
        sleep 2
    done
}
targets() {
    fetch "$prom/api/v1/targets" | jq -e '.data.activeTargets | length == 5 and all(.[]; .health == "up")' >/dev/null
}
dashboard() {
    fetch --netrc-file "$work/netrc" "$grafana/api/dashboards/uid/aurameme-overview" |
        jq -e '.meta.provisioned and (.dashboard.panels | length) == 10' >/dev/null
}
metric_present() {
    query "$1" | jq -e '.data.result | any((.value[1] | tonumber) > 0)' >/dev/null
}

dc config --quiet
dc up --detach --no-build --wait --wait-timeout 50 db
db=$(dc ps -q db)
docker exec -i -e AURAMEME_MONITOR_DB_PASSWORD "$db" \
    psql -qX -v ON_ERROR_STOP=1 -U postgres -d aurameme_qa < "$root/monitoring/postgres-role.sql"
grants=$(docker exec "$db" psql -XAt -U postgres -d aurameme_qa -c \
    "SELECT rolcanlogin, rolsuper, rolcreaterole, rolcreatedb, rolreplication, rolbypassrls, rolconnlimit
       FROM pg_roles WHERE rolname='aurameme_monitor'")
test "$grants" = 't|f|f|f|f|f|2'

dc up --detach --no-build --wait --wait-timeout 100
http="http://$(dc port frontend 8080)"
prom="http://$(dc port prometheus 9090)"
grafana="http://$(dc port grafana 3000)"
test "$(docker exec "$db" psql -XAt -U postgres -d aurameme_qa -c \
    "SELECT has_table_privilege('aurameme_monitor','public.users','SELECT,INSERT,UPDATE,DELETE'),
            pg_has_role('aurameme_monitor','pg_monitor','MEMBER')")" = 'f|f'
dc exec -T prometheus promtool check config /etc/prometheus/prometheus.yml </dev/null
dc exec -T prometheus promtool test rules /etc/prometheus/alerts.test.yml </dev/null
wait_until 70 targets
wait_until 45 dashboard
fetch --netrc-file "$work/netrc" --get --data-urlencode query=up \
    "$grafana/api/datasources/proxy/uid/aurameme-prometheus/api/v1/query" |
    jq -e '.data.result | length == 5' >/dev/null
for service in prometheus grafana; do
    docker inspect "$(dc ps -q "$service")" --format '{{json .HostConfig.PortBindings}}' |
        jq -e 'all(.[][]; .HostIp == "127.0.0.1")' >/dev/null
done
wait_until 60 metric_present 'pg_up{job="postgres"}'
wait_until 45 metric_present 'node_memory_MemTotal_bytes'
wait_until 45 metric_present 'aurameme_storage_available_bytes{storage="media"}'
wait_until 45 metric_present 'aurameme_service_healthy{service="frontend"}'
test "$(curl --silent --max-time 4 -o /dev/null -w '%{http_code}' "$http/metrics")" = 404
for i in {1..12}; do fetch "$http/api/v1/posts?page_size=1" >/dev/null; done
curl --silent --max-time 4 -D "$work/headers" -o /dev/null "$http/api/private-sample?contact=synthetic%40example.invalid"
grep -Eiq '^x-request-id: req_[a-f0-9]{32}' "$work/headers"
request=$(awk 'tolower($1)=="x-request-id:" {gsub(/\r/,"",$2);print $2}' "$work/headers")
docker logs "$(dc ps -q backend)" 2>&1 | jq -R -s -e --arg request "$request" '
    split("\n") | map(fromjson?) | any(.request_id==$request and .route=="unmatched")' >/dev/null
if docker logs "$(dc ps -q backend)" 2>&1 | grep -E 'private-sample|synthetic(%40|@)example'; then exit 1; fi

counter='sum(aurameme_http_request_duration_seconds_count{status_class="2xx"})'
wait_until 45 metric_present "$counter"
# Use the Prometheus query clock and preserve its fractional timestamp.
read -r at before < <(query "$counter" | jq -er '.data.result[0].value | @tsv')
echo 'Targets, role isolation, dashboard, private metrics, bounded request logs PASS'

docker stats --no-stream --format '{{json .}}' $(dc ps -q prometheus grafana node-exporter postgres-exporter service-probes) |
    jq -c '{Name,CPUPerc,MemUsage,MemPerc,PIDs}'
frontend=$(dc ps -q frontend)
docker stop "$frontend" "$db" >/dev/null
alerts_firing() {
    fetch "$prom/api/v1/alerts" | jq -e '
      .data.alerts | any(.state=="firing" and .labels.alertname=="ServiceDown" and .labels.service=="frontend")
      and any(.state=="firing" and .labels.alertname=="DatabaseUnavailable")' >/dev/null
}
if ! wait_until 165 alerts_firing; then
    fetch "$prom/api/v1/alerts" | jq -c '[.data.alerts[] | {state, activeAt, alert: .labels.alertname, service: .labels.service}]' >&2
    exit 1
fi
docker start "$db" "$frontend" >/dev/null
wait_until 70 metric_present 'aurameme_service_healthy{service="frontend"}'
wait_until 70 metric_present 'pg_up{job="postgres"}'
echo 'Disposable frontend and database outage fired alerts; both services recovered PASS'

dc restart prometheus grafana
prom="http://$(dc port prometheus 9090)"
grafana="http://$(dc port grafana 3000)"
wait_until 60 dashboard
wait_until 60 targets
test "$(query "$counter" --data-urlencode "time=$at" | jq -er '.data.result[0].value[1]')" = "$before"
echo 'Provisioned dashboard and historical Prometheus sample persisted across restart PASS'
