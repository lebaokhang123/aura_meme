#!/usr/bin/env bash
set -Eeuo pipefail
image=$1
name=$2
output=$3
inventory=${4:-alpine}
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
work=$(mktemp -d)
trap 'rm -f -- "$work/image.tar" "$work/findings.json"; rmdir -- "$work"' EXIT
mkdir -p -- "$output"
docker save "$image" -o "$work/image.tar"
trivy image --input "$work/image.tar" --timeout 8m --scanners vuln --format cyclonedx --output "$output/$name.cdx.json"
trivy image --input "$work/image.tar" --timeout 8m --scanners vuln --list-all-pkgs --format json --output "$work/findings.json"
case "$inventory" in
    alpine)
        jq -e '.Metadata.OS.Family == "alpine" and
            any(.Results[]?; .Class == "os-pkgs" and (.Packages | length) > 0)' "$work/findings.json" >/dev/null
        ;;
    gobinary)
        jq -e 'any(.Results[]?; .Type == "gobinary" and (.Packages | length) > 0)' "$work/findings.json" >/dev/null
        ;;
    *) echo "Unknown package inventory: $inventory" >&2; exit 2 ;;
esac
jq -r '"Inventory: \(.Metadata.OS.Family // "Go binaries") \(.Metadata.OS.Name // "") (\([.Results[]?.Packages[]?] | length) packages)"' "$work/findings.json"
echo "Runtime image: $image"
bash "$root/print-trivy.sh" "$work/findings.json" gate
