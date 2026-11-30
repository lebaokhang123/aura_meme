#!/usr/bin/env bash
set -Eeuo pipefail
work=$(mktemp -d)
trap 'rm -f -- "$work/runtime.txt" "$work/runtime.json" "$work/tests.json"; rmdir -- "$work"' EXIT
docker run --rm --network none --entrypoint python aurameme-d03-backend:local -c '
import importlib.metadata as metadata
for dist in metadata.distributions():
    print("{}=={}".format(dist.metadata["Name"], dist.version))
' > "$work/runtime.txt"
audit() {
    local manifest=$1 report=$2 status=0
    pip-audit --no-deps --disable-pip --requirement "$manifest" --format json --output "$report" || status=$?
    if (( status > 1 )); then return "$status"; fi
    jq -e '(.dependencies | type == "array") and (.dependencies | length > 0)' "$report" >/dev/null
}
audit "$work/runtime.txt" "$work/runtime.json"
audit backend/requirements-ci.txt "$work/tests.json"
echo 'Python runtime advisories (all severities gated; pip-audit does not supply severity):'
jq -r '.dependencies[] | .name as $name | .version as $version | .vulns[]? | [$name,$version,.id,(.fix_versions | join(","))] | @tsv' "$work/runtime.json"
echo 'Python test-only advisories (reported separately):'
jq -r --slurpfile runtime "$work/runtime.json" '
  ($runtime[0].dependencies | map(.name | ascii_downcase | gsub("[-_.]";"-"))) as $installed
  | .dependencies[] | select((.name|ascii_downcase|gsub("[-_.]";"-")) as $name | $installed | index($name) | not)
  | .name as $name | .version as $version | .vulns[]? | [$name,$version,.id,(.fix_versions | join(","))] | @tsv
' "$work/tests.json"
jq -e 'all(.dependencies[]; ((.vulns // []) | length) == 0 and (has("skip_reason") | not))' "$work/runtime.json" >/dev/null
