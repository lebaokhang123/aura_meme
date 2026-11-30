#!/usr/bin/env bash
set -Eeuo pipefail
image=$1
name=$2
output=$3
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
work=$(mktemp -d)
trap 'rm -f -- "$work/image.tar" "$work/findings.json"; rmdir -- "$work"' EXIT
mkdir -p -- "$output"
docker save "$image" -o "$work/image.tar"
trivy image --input "$work/image.tar" --timeout 8m --scanners vuln --format cyclonedx --output "$output/$name.cdx.json"
trivy image --input "$work/image.tar" --timeout 8m --scanners vuln --list-all-pkgs --format json --output "$work/findings.json"
jq -e '.Metadata.OS.Family == "alpine" and
    any(.Results[]?; .Class == "os-pkgs" and (.Packages | length) > 0)' "$work/findings.json" >/dev/null
jq -r '"Detected \(.Metadata.OS.Family) \(.Metadata.OS.Name) with \([.Results[]?.Packages[]?] | length) inventoried packages"' \
    "$work/findings.json"
echo "Runtime image: $image"
bash "$root/print-trivy.sh" "$work/findings.json" gate
