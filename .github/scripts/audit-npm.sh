#!/usr/bin/env bash
set -Eeuo pipefail
work=$(mktemp -d)
trap 'rm -f -- "$work/runtime.json" "$work/all.json"; rmdir -- "$work"' EXIT
report() {
    local destination=$1 status=0
    shift
    npm audit --json "$@" >"$destination" || status=$?
    if (( status > 1 )); then return "$status"; fi
    jq -e '.auditReportVersion == 2 and (.metadata.vulnerabilities | type == "object")' "$destination" >/dev/null
}
report "$work/runtime.json" --omit=dev
report "$work/all.json"
echo 'npm runtime findings by severity:'
jq -c '.metadata.vulnerabilities' "$work/runtime.json"
jq -r '.vulnerabilities | to_entries[] | [.key,.value.severity,.value.range] | @tsv' "$work/runtime.json"
echo 'npm dev-only findings (packages absent from runtime report):'
jq -r --slurpfile runtime "$work/runtime.json" '
  .vulnerabilities | to_entries[] | select(.key as $name | $runtime[0].vulnerabilities | has($name) | not)
  | [.key,.value.severity,.value.range] | @tsv
' "$work/all.json"
jq -e '.metadata.vulnerabilities | (.high + .critical) == 0' "$work/runtime.json" >/dev/null
