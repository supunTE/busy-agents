#!/bin/sh
# Slack Reader: connects your agent to Slack's official MCP server
# (https://mcp.slack.com/mcp) as you, read-only.
# Your agent platform runs this as a local (stdio) MCP server.
#
#   agent <-> readonly-proxy.js <-> mcp-remote <-> Slack MCP server
#
# - mcp-remote (a small, widely used bridge, pinned to one version) gets the
#   Authorization header by running "token.sh headers", so the token is never
#   on a command line, in a config file or in the environment of the platform.
# - readonly-proxy.js hides Slack tools that could change something and
#   blocks calls to them.
# Save your token first with: sh token.sh setup

set -eu

HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
URL=${SLACK_READER_URL:-https://mcp.slack.com/mcp}
BRIDGE=mcp-remote@0.18.1

say() { printf 'slack-reader: %s\n' "$*" >&2; }

# Platforms often start MCP servers with a short PATH.
for _d in /opt/homebrew/bin /usr/local/bin "$HOME/.volta/bin" "$HOME/.local/bin"; do
  [ -d "$_d" ] && case ":$PATH:" in *":$_d:"*) ;; *) PATH="$PATH:$_d" ;; esac
done
export PATH

command -v node >/dev/null 2>&1 || { say "Node.js 18+ not found. Install it from https://nodejs.org"; exit 1; }
command -v npx >/dev/null 2>&1 || { say "npx not found (it comes with Node.js)"; exit 1; }
sh "$HERE/token.sh" headers >/dev/null || exit 1

exec node "$HERE/readonly-proxy.js" -- \
  npx -y "$BRIDGE" "$URL" \
  --header-command "sh '$HERE/token.sh' headers" \
  --no-oauth
