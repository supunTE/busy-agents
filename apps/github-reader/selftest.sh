#!/bin/sh
# Self-test for GitHub Reader. Starts the server through start.sh, asks it
# for its tool list (no GitHub data is read), and checks that every tool is
# read-only. Usage: sh selftest.sh <empty-temp-folder>
# Last line: "PASS N read-only tools: ..." or "FAIL ...".

set -u
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
TMP=${1:?usage: selftest.sh <temp-folder>}
OUT="$TMP/tools.jsonl"
: > "$OUT"

{
  printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"busy-agents-selftest","version":"1"}}}'
  printf '%s\n' '{"jsonrpc":"2.0","method":"notifications/initialized"}'
  printf '%s\n' '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
  _i=0
  while [ "$_i" -lt 20 ] && ! grep -q '"id":2' "$OUT"; do
    sleep 1
    _i=$((_i + 1))
  done
} | sh "$HERE/start.sh" > "$OUT" 2> "$TMP/server.log"

LIST=$(grep '"id":2' "$OUT" | head -n 1)
if [ -z "$LIST" ]; then
  grep 'github-reader:' "$TMP/server.log" >&2
  echo "FAIL the server did not answer (see the lines above)"
  exit 1
fi

NAMES=$(printf '%s\n' "$LIST" | grep -o '"name":"[a-z0-9_]*"' | sed 's/"name":"//; s/"$//' | sort -u)
COUNT=$(printf '%s\n' "$NAMES" | grep -c .)
if [ "$COUNT" -eq 0 ]; then
  echo "FAIL the server offered no tools"
  exit 1
fi

WRITE=$(printf '%s\n' "$NAMES" | grep -E '^(create|update|merge|delete|push|add|remove|request|submit|fork|assign|dismiss|rerun|cancel|run|trigger|reprioritize|sub_issue_write|issue_write|label_write|star|unstar|mark|manage)' || true)
if [ -n "$WRITE" ] || printf '%s\n' "$LIST" | grep -q '"readOnlyHint":false'; then
  echo "FAIL write tools are offered: $(printf '%s ' $WRITE)"
  exit 1
fi

printf 'PASS %s read-only tools: %s\n' "$COUNT" "$(printf '%s\n' "$NAMES" | paste -sd ',' - | sed 's/,/, /g')"
