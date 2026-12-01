#!/usr/bin/env bash
set -Eeuo pipefail
if (( $# != 2 )); then
    echo "Usage: $0 {trivy|gitleaks} output-directory" >&2
    exit 2
fi
tool=$1
output=$2
case "$tool" in
    trivy)
        url=https://github.com/aquasecurity/trivy/releases/download/v0.76.2/trivy_0.76.2_Linux-64bit.tar.gz
        sha=bc0fc726e017b8927a62b2d3531d7a84ee01769daf5c99ed866dced54089fdbf
        ;;
    gitleaks)
        url=https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
        sha=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
        ;;
    *)
        echo "Unsupported scanner: $tool" >&2
        exit 2
        ;;
esac
tmp=$(mktemp)
trap 'rm -f -- "$tmp"' EXIT
curl --fail --silent --show-error --location --retry 3 --connect-timeout 10 --max-time 120 "$url" -o "$tmp"
printf '%s  %s\n' "$sha" "$tmp" | sha256sum --check --status
mkdir -p -- "$output"
tar -xzf "$tmp" -C "$output" "$tool"
