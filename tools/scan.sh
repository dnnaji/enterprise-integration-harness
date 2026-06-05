#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CACHE_ROOT="${TMPDIR:-/tmp}/ballerina-integration-harness-scan"

for root in "$ROOT/integrations" "$ROOT/examples"; do
  [ -d "$root" ] || continue
  find "$root" -mindepth 2 -maxdepth 2 -name Ballerina.toml 2>/dev/null | sort | while IFS= read -r manifest; do
    package_dir="$(dirname "$manifest")"
    package="$(basename "$package_dir")"
    (cd "$package_dir" && bal scan --target-dir "$CACHE_ROOT/$package")
  done
done
