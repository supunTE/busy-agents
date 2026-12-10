# App definition read by busy-agents.sh (sourced, not run on its own).
# It names the app, checks this computer, and runs the self-test.

APP_TITLE="GitHub Reader"
APP_SUMMARY="Read-only GitHub for your agents through your own GitHub CLI login. Reaches private and organisation repos without the organisation approving a third-party app."

_brew_fix="macOS or Linux with Homebrew: brew install"
app_checks() {
  need GH "GitHub CLI (gh)" 2.0 \
    "$_brew_fix gh (others: https://cli.github.com), then run: gh auth login --scopes repo,read:org" \
    gh /opt/homebrew/bin/gh /usr/local/bin/gh
  need SERVER "GitHub MCP server (github-mcp-server)" "" \
    "$_brew_fix github-mcp-server (others: download a release from https://github.com/github/github-mcp-server/releases and put it on your PATH)" \
    github-mcp-server /opt/homebrew/bin/github-mcp-server /usr/local/bin/github-mcp-server
  if [ -n "${GH:-}" ]; then
    if "$GH" auth token --hostname "${GITHUB_READER_HOST:-github.com}" >/dev/null 2>&1; then
      printf 'PASS  Signed in to GitHub CLI (%s)\n' "${GITHUB_READER_HOST:-github.com}"
    else
      printf 'FAIL  Signed in to GitHub CLI (%s): not signed in\n' "${GITHUB_READER_HOST:-github.com}"
      printf '      fix: run in your own terminal: gh auth login --scopes repo,read:org\n'
      CHECK_FAILED=1
    fi
  fi
}

# Runs inside the installed app folder. $1 is an empty temp folder.
# Asks the server for its tool list (reads no GitHub data) and fails if any
# tool could write.
APP_TEST_LABEL="Start the server and list its tools (all must be read-only)"
APP_TEST_EXPECT='^PASS [0-9]+ read-only tools'
app_test() {
  sh ./selftest.sh "$1"
}
