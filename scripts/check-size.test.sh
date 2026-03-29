#!/usr/bin/env bash
# Test suite for check-size.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CHECK_SCRIPT="$SCRIPT_DIR/check-size.sh"
TMPDIR_TEST="$(mktemp -d)"
PASS=0
FAIL=0

trap 'rm -rf "$TMPDIR_TEST"' EXIT

run_test() {
  local name="$1"
  local expected_exit="$2"
  shift 2
  local actual_exit=0
  "$@" > /dev/null 2>&1 || actual_exit=$?
  if [ "$actual_exit" -eq "$expected_exit" ]; then
    echo "PASS: $name"
    PASS=$((PASS + 1))
  else
    echo "FAIL: $name (expected exit $expected_exit, got $actual_exit)"
    FAIL=$((FAIL + 1))
  fi
}

# Test A — small file (100 bytes) should pass
small_file="$TMPDIR_TEST/small.html"
head -c 100 /dev/zero > "$small_file"
run_test "small file (100 bytes) exits 0" 0 bash "$CHECK_SCRIPT" "$small_file"

# Test B — large file (5121 bytes) should fail
large_file="$TMPDIR_TEST/large.html"
head -c 5121 /dev/zero > "$large_file"
run_test "large file (5121 bytes) exits non-zero" 1 bash "$CHECK_SCRIPT" "$large_file"

# Test C — boundary file (exactly 5120 bytes) should pass
boundary_file="$TMPDIR_TEST/boundary.html"
head -c 5120 /dev/zero > "$boundary_file"
run_test "boundary file (5120 bytes) exits 0" 0 bash "$CHECK_SCRIPT" "$boundary_file"

# Test D — real index.html should pass
run_test "real index.html exits 0" 0 bash "$CHECK_SCRIPT" "$SCRIPT_DIR/../index.html"

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
