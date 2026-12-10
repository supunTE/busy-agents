#!/bin/sh
# GitHub Reader: starts GitHub's official MCP server (github-mcp-server) in
# read-only mode, signed in with your own GitHub CLI (gh) login.
# Your agent platform runs this as a local (stdio) MCP server.
#
# Nothing is stored: the token is read from gh each time the server starts
# and handed only to the server process. It is never printed or logged.
#
# Optional settings (environment):
#   GITHUB_READER_TOOLSETS  tool groups to load (default: repos,pull_requests,issues)
#   GITHUB_READER_HOST      GitHub Enterprise host name (default: github.com)

set -eu

say() { printf 'github-reader: %s\n' "$*" >&2; }

# Platforms often start MCP servers with a short PATH, so also look in the
# usual install folders.
find_cmd() {
  _name=$1
  shift
  if command -v "$_name" >/dev/null 2>&1; then command -v "$_name"; return 0; fi
  for _p in "$@"; do
    if [ -x "$_p/$_name" ]; then printf '%s\n' "$_p/$_name"; return 0; fi
  done
  return 1
}
DIRS="/opt/homebrew/bin /usr/local/bin $HOME/.local/bin $HOME/go/bin /usr/bin"

# shellcheck disable=SC2086
GH=$(find_cmd gh $DIRS) || { say "gh (GitHub CLI) not found. Install it: https://cli.github.com"; exit 1; }
# shellcheck disable=SC2086
SERVER=$(find_cmd github-mcp-server $DIRS) || {
  say "github-mcp-server not found. Install it: brew install github-mcp-server (or see https://github.com/github/github-mcp-server)"
  exit 1
}

HOST=${GITHUB_READER_HOST:-github.com}
TOKEN=$("$GH" auth token --hostname "$HOST" 2>/dev/null) || TOKEN=''
if [ -z "$TOKEN" ]; then
  say "not signed in to $HOST. Run: gh auth login --hostname $HOST --scopes repo,read:org"
  exit 1
fi
GITHUB_PERSONAL_ACCESS_TOKEN=$TOKEN
export GITHUB_PERSONAL_ACCESS_TOKEN
unset TOKEN

set -- stdio --read-only --toolsets "${GITHUB_READER_TOOLSETS:-repos,pull_requests,issues}"
[ "$HOST" = github.com ] || set -- "$@" --gh-host "$HOST"

# --read-only is always on: this app never offers write tools.
exec "$SERVER" "$@"
