#!/usr/bin/env bash
# Usage: check-size.sh [file]
# Exits 0 if file is ≤ 5120 bytes, non-zero otherwise.
set -euo pipefail

MAX_BYTES=5120
FILE="${1:-index.html}"

if [ ! -f "$FILE" ]; then
  echo "Error: $FILE not found" >&2
  exit 2
fi

BYTES=$(wc -c < "$FILE" | tr -d ' ')

if [ "$BYTES" -le "$MAX_BYTES" ]; then
  echo "✓ $FILE is $BYTES bytes (≤ $MAX_BYTES)"
  exit 0
else
  echo "✗ $FILE is $BYTES bytes (> $MAX_BYTES)"
  exit 1
fi
