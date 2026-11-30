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
trivy image --input "$work/image.tar" --timeout 8m --scanners vuln --format json --output "$work/findings.json"
echo "Runtime image: $image"
bash "$root/print-trivy.sh" "$work/findings.json" gate
