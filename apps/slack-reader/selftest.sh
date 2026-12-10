#!/bin/sh
# Self-test for Slack Reader. Usage: sh selftest.sh <empty-temp-folder>
# 1. Checks the read-only guard against a pretend server (no network).
# 2. If a token is saved on this computer: checks it with Slack and lists the
#    tools Slack offers through start.sh (reads no messages).
# Last line: "PASS ..." or "FAIL ...".

set -u
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
TMP=${1:?usage: selftest.sh <temp-folder>}

# ask OUT CMD...: send initialize + tools/list (+ two calls) to an MCP server
# over stdio, wait up to 40 s for the answers, then close it.
ask() {
  _out=$1
  shift
  : > "$_out"
  {
    printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"busy-agents-selftest","version":"1"}}}'
    printf '%s\n' '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    printf '%s\n' '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
    if [ -n "${CALLS:-}" ]; then
      printf '%s\n' '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"slack_send_message","arguments":{}}}'
      printf '%s\n' '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"slack_read_channel","arguments":{}}}'
    fi
    _i=0
    while [ "$_i" -lt 40 ] && ! grep -q "\"id\":${LAST:-2}[,}]" "$_out"; do
      sleep 1
      _i=$((_i + 1))
    done
  } | "$@" > "$_out" 2> "$_out.log"
}

# 1. Guard
CALLS=1 LAST=4 ask "$TMP/guard.jsonl" node "$HERE/readonly-proxy.js" -- node "$HERE/selftest-server.js"
LIST=$(grep '"id":2[,}]' "$TMP/guard.jsonl")
SEND=$(grep '"id":3[,}]' "$TMP/guard.jsonl")
READ=$(grep '"id":4[,}]' "$TMP/guard.jsonl")
case $LIST in *slack_send_message*|*slack_create_canvas*|'') echo "FAIL the guard did not hide the writing tools"; exit 1 ;; esac
case $LIST in *slack_search_public*slack_read_channel*) ;; *) echo "FAIL the guard hid reading tools"; exit 1 ;; esac
case $SEND in *Blocked*) ;; *) echo "FAIL the guard let a writing call through"; exit 1 ;; esac
case $READ in *'REACHED slack_read_channel'*) ;; *) echo "FAIL the guard blocked a reading call"; exit 1 ;; esac
echo "PASS  read-only guard: hides and blocks writing tools, passes reading tools"

# 2. Token and Slack
if ! sh "$HERE/token.sh" headers >/dev/null 2>&1; then
  echo "PASS read-only guard works; no Slack token saved on this computer (fine if you connected through your platform's settings page, otherwise run: sh token.sh setup)"
  exit 0
fi
if ! sh "$HERE/token.sh" check; then
  echo "FAIL Slack did not accept the saved token (see above)"
  exit 1
fi
ask "$TMP/slack.jsonl" sh "$HERE/start.sh"
LIST=$(grep '"id":2[,}]' "$TMP/slack.jsonl")
if [ -z "$LIST" ]; then
  grep -E 'slack-reader:|readonly-guard:|Error|error' "$TMP/slack.jsonl.log" | tail -n 5 >&2
  echo "FAIL Slack's MCP server did not answer (see above; is Agents > Model Context Protocol switched on in your Slack app?)"
  exit 1
fi
COUNT=$(printf '%s\n' "$LIST" | grep -o '"name":"[a-z0-9_]*"' | sort -u | grep -c .)
HIDDEN=$(grep 'readonly-guard:' "$TMP/slack.jsonl.log" | tail -n 1 | sed 's/.*hidden: //')
echo "PASS read-only guard works; Slack offers $COUNT read tools through start.sh (hidden: ${HIDDEN:-none})"
