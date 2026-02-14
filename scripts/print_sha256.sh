#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <file-path>" >&2
  exit 1
fi

if command -v shasum >/dev/null 2>&1; then
  shasum -a 256 "$1" | awk '{print $1}'
else
  openssl dgst -sha256 "$1" | awk '{print $2}'
fi
