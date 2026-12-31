#!/usr/bin/env bash
# Smoke tests for ./taskman: initial state is read from stdin,
# the subcommand comes from argv[1] (list / done / add / pending).
set -euo pipefail

BIN="${1:-./taskman}"
[ -x "$BIN" ] || { echo "FAIL: $BIN is not executable" >&2; exit 1; }

INPUT=$'1 5 0 Buy milk\n2 1 1 Ship release'

fail() { echo "FAIL: $1" >&2; exit 1; }

assert_contains() { # <haystack> <needle> <label>
  case "$1" in
    *"$2"*) ;;
    *) fail "$3: expected output to contain '$2', got: $1" ;;
  esac
}

assert_matches() { # <haystack> <regex> <label>
  printf '%s\n' "$1" | grep -Eiq "$2" || fail "$3: expected output to match /$2/, got: $1"
}

assert_not_contains() { # <haystack> <needle> <label>
  case "$1" in
    *"$2"*) fail "$3: expected output NOT to contain '$2', got: $1" ;;
    *) ;;
  esac
}

echo "== list =="
OUT=$(printf '%s\n' "$INPUT" | "$BIN" list)
printf '%s\n' "$OUT"
assert_contains "$OUT" "Buy milk" "list"
assert_contains "$OUT" "Ship release" "list"
# Total should report 2 tasks (e.g. "Total: 2", "2 tasks", or a bare "2" line).
assert_matches "$OUT" '(total|count|tổng|tong)[^0-9]*2|2[^0-9].*(task|item|total)|^[[:space:]]*2[[:space:]]*$' "list total=2"

echo "== done 1 =="
OUT=$(printf '%s\n' "$INPUT" | "$BIN" done 1)
printf '%s\n' "$OUT"
assert_contains "$OUT" "Buy milk" "done 1"
# Task 1 must now read as done (confirmation text or updated status flag).
assert_matches "$OUT" '1[[:space:]]+5[[:space:]]+1[[:space:]]+Buy milk|done.*Buy milk|Buy milk.*done' "done 1 marks Buy milk done"

echo "== add 3 2 Call mom =="
OUT=$(printf '%s\n' "$INPUT" | "$BIN" add 3 2 "Call mom")
printf '%s\n' "$OUT"
assert_contains "$OUT" "Buy milk" "add"
assert_contains "$OUT" "Ship release" "add"
assert_contains "$OUT" "Call mom" "add"
assert_matches "$OUT" '(total|count|tổng|tong)[^0-9]*3|3[^0-9].*(task|item|total)|^[[:space:]]*3[[:space:]]*$' "add total=3"

echo "== pending =="
OUT=$(printf '%s\n' "$INPUT" | "$BIN" pending)
printf '%s\n' "$OUT"
assert_contains "$OUT" "Buy milk" "pending"
assert_not_contains "$OUT" "Ship release" "pending excludes done task"

echo "SMOKE OK"
