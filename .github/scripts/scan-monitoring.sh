#!/usr/bin/env bash
set -Eeuo pipefail
output=$1
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
failed=0
bash "$root/scan-runtime.sh" aurameme-d05-grafana:local grafana "$output" || failed=1
# The overlay is the source of truth for the scanned image digests.
while read -r name format; do
    image=$(awk -v service="$name" '$0 == "  " service ":" {in_service=1; next}
      /^  [a-z]/ {in_service=0}
      in_service && $1=="image:" {print $2}' compose.monitoring.yaml)
    if [[ ! "$image" =~ @sha256:[a-f0-9]{64}$ ]]; then
        echo "A pinned image is required for $name." >&2
        failed=1
        continue
    fi
    docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image"
    bash "$root/scan-runtime.sh" "$image" "$name" "$output" "$format" || failed=1
done <<'IMAGES'
prometheus gobinary
node-exporter gobinary
postgres-exporter gobinary
IMAGES
exit "$failed"
