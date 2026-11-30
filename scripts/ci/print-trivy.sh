#!/usr/bin/env bash
set -Eeuo pipefail
report=$1
policy=$2
jq -e '.SchemaVersion == 2 and has("ArtifactName")' "$report" >/dev/null
jq -r '
  [.Results[]? | (.Vulnerabilities[]?, .Misconfigurations[]?)]
  | group_by(.Severity)
  | if length == 0 then "No findings" else .[] | "\(.[0].Severity): \(length)" end
' "$report"
jq -r '
  .Results[]? | .Target as $target | (.Vulnerabilities[]?, .Misconfigurations[]?)
  | select(.Severity == "HIGH" or .Severity == "CRITICAL")
  | [$target, (.VulnerabilityID // .ID), (.PkgName // .Title), (.InstalledVersion // ""), (.FixedVersion // "no fix reported"), .Severity] | @tsv
' "$report"
if [[ "$policy" == gate ]]; then
    jq -e 'all(.Results[]? | .Vulnerabilities[]?; .Severity != "HIGH" and .Severity != "CRITICAL")' "$report" >/dev/null
elif [[ "$policy" == filesystem ]]; then
    jq -e 'all(.Results[]? | .Misconfigurations[]?;
        .Status != "FAIL" or (.Severity != "HIGH" and .Severity != "CRITICAL"))' "$report" >/dev/null
else
    echo "Unknown Trivy policy: $policy" >&2
    exit 2
fi
