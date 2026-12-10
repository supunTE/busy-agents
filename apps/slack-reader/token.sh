#!/bin/sh
# Slack Reader token helper. Keeps your Slack user token out of chats,
# command lines and config files.
#
#   sh token.sh setup     Ask for the token (hidden), check it with Slack,
#                         warn about write scopes, and save it securely.
#   sh token.sh check     Check the saved token with Slack (prints who and where).
#   sh token.sh forget    Delete the saved token.
#   sh token.sh where     Show which store is used.
#   sh token.sh headers   Print the Authorization header line. Used by
#                         start.sh only; do not run it where others can see.
#
# Where the token is saved, first that works:
#   macOS Keychain (security), Linux Secret Service (secret-tool), else a
#   file only you can read: ~/.config/busy-agents/slack-reader/token
# Settings (environment, optional):
#   SLACK_READER_TOKEN   use this token instead of a saved one (for platforms
#                        that keep it in their own secret settings)
#   SLACK_READER_STORE   keychain | secret-tool | file (force one store)
#   SLACK_READER_NAME    name of the saved entry (default busy-agents-slack-reader)

set -u
umask 077

NAME=${SLACK_READER_NAME:-busy-agents-slack-reader}
ACCOUNT=${USER:-$(id -un)}
FILE="${XDG_CONFIG_HOME:-$HOME/.config}/busy-agents/slack-reader/token"
API=${SLACK_READER_API:-https://slack.com/api}

say() { printf '%s\n' "$*" >&2; }
fail() { say "slack-reader: $*"; exit 1; }

store() {
  if [ -n "${SLACK_READER_STORE:-}" ]; then
    printf '%s\n' "$SLACK_READER_STORE"
  elif command -v security >/dev/null 2>&1 && [ "$(uname -s)" = Darwin ]; then
    echo keychain
  elif command -v secret-tool >/dev/null 2>&1 && [ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
    echo secret-tool
  else
    echo file
  fi
}

valid() {
  printf '%s' "$1" | grep -Eq '^xoxp-[A-Za-z0-9-]{20,}$'
}

# save TOKEN: never passes the token as a command argument.
save() {
  case $(store) in
    keychain)
      printf 'add-generic-password -U -s %s -a %s -l %s -w %s\n' \
        "$NAME" "$ACCOUNT" "$NAME" "$1" | security -i >/dev/null 2>&1 \
        || fail "could not save to the macOS Keychain"
      echo "macOS Keychain (entry: $NAME)" ;;
    secret-tool)
      printf '%s' "$1" | secret-tool store --label="$NAME" service "$NAME" account "$ACCOUNT" \
        || fail "could not save with secret-tool"
      echo "Secret Service (entry: $NAME)" ;;
    file)
      mkdir -p "$(dirname "$FILE")" || fail "cannot create $(dirname "$FILE")"
      ( umask 077; printf '%s\n' "$1" > "$FILE.tmp" ) && chmod 600 "$FILE.tmp" && mv "$FILE.tmp" "$FILE" \
        || fail "could not write $FILE"
      echo "$FILE (only you can read it)" ;;
    *) fail "unknown SLACK_READER_STORE: $(store)" ;;
  esac
}

load() {
  if [ -n "${SLACK_READER_TOKEN:-}" ]; then
    printf '%s\n' "$SLACK_READER_TOKEN"
    return 0
  fi
  case $(store) in
    keychain) security find-generic-password -s "$NAME" -a "$ACCOUNT" -w 2>/dev/null ;;
    secret-tool) secret-tool lookup service "$NAME" account "$ACCOUNT" 2>/dev/null ;;
    file) [ -r "$FILE" ] && head -n 1 "$FILE" ;;
    *) return 1 ;;
  esac
}

forget() {
  case $(store) in
    keychain) security delete-generic-password -s "$NAME" -a "$ACCOUNT" >/dev/null 2>&1 ;;
    secret-tool) secret-tool clear service "$NAME" account "$ACCOUNT" >/dev/null 2>&1 ;;
    file) [ -f "$FILE" ] && rm -f "$FILE" ;;
    *) false ;;
  esac
}

# field NAME JSON: the string value of one top-level field (simple cases).
field() {
  printf '%s' "$2" | sed -n "s/.*\"$1\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/\1/p"
}

# verify TOKEN: asks Slack who the token belongs to. The token goes to curl
# through its config on stdin, never on the command line.
verify() {
  _tmp=$(mktemp -d 2>/dev/null || mktemp -d -t slack-reader) || fail "cannot create a temp folder"
  printf 'header = "Authorization: Bearer %s"\n' "$1" |
    curl -sS --max-time 20 -K - -D "$_tmp/h" -o "$_tmp/b" "$API/auth.test" 2>"$_tmp/e"
  _rc=$?
  if [ "$_rc" -ne 0 ]; then
    say "slack-reader: could not reach Slack: $(head -n 1 "$_tmp/e")"
    rm -rf "$_tmp"
    return 2
  fi
  _body=$(tr -d '\n' < "$_tmp/b")
  _scopes=$(grep -i '^x-oauth-scopes:' "$_tmp/h" | head -n 1 | cut -d: -f2- | tr -d ' \r')
  rm -rf "$_tmp"
  if ! printf '%s' "$_body" | grep -Eq '"ok"[[:space:]]*:[[:space:]]*true'; then
    _err=$(field error "$_body")
    say "slack-reader: Slack refused the token (${_err:-unknown error})."
    case $_err in
      invalid_auth|not_authed) say "  Copy the User OAuth Token again from your Slack app (OAuth & Permissions)." ;;
      token_revoked|token_expired|account_inactive) say "  Reinstall your Slack app to the workspace and copy the new User OAuth Token." ;;
    esac
    return 1
  fi
  _user=$(field user "$_body")
  _team=$(field team "$_body")
  printf 'OK    Slack accepted the token: %s in %s\n' "${_user:-?}" "${_team:-?}"
  _write=$(printf '%s' "$_scopes" | tr ',' '\n' | grep -E ':write|^chat:|^mcp:' | paste -sd ',' - | sed 's/,/, /g')
  if [ -n "$_write" ]; then
    printf 'NOTE  The token also has scopes that can change things: %s\n' "$_write"
    printf '      Start through start.sh to keep the read-only guard, and remove these scopes\n'
    printf '      in your Slack app (OAuth & Permissions, then reinstall) where Slack allows it.\n'
  else
    printf 'OK    Read scopes only\n'
  fi
  return 0
}

cmd_setup() {
  [ -t 0 ] || fail "run setup in your own terminal (it asks for the token without showing it)"
  command -v curl >/dev/null 2>&1 || fail "curl is needed to check the token"
  _old=$(stty -g 2>/dev/null)
  trap 'stty "$_old" 2>/dev/null; exit 130' INT TERM
  stty -echo 2>/dev/null
  printf 'Paste your Slack User OAuth Token (starts with xoxp-). It stays hidden.\nToken: ' >&2
  IFS= read -r TOKEN
  stty "$_old" 2>/dev/null
  trap - INT TERM
  printf '\n' >&2
  TOKEN=$(printf '%s' "$TOKEN" | tr -d ' \r\t')
  case $TOKEN in
    xoxb-*) fail "that is a bot token (xoxb-). Copy the User OAuth Token (xoxp-) instead." ;;
  esac
  valid "$TOKEN" || fail "that does not look like a Slack user token (xoxp-...). Nothing was saved."
  verify "$TOKEN" || fail "nothing was saved."
  _where=$(save "$TOKEN") || exit 1
  TOKEN=''
  printf 'Saved in %s.\nNext: connect start.sh to your agent (SETUP.md), then run the test.\n' "$_where"
}

cmd_check() {
  command -v curl >/dev/null 2>&1 || fail "curl is needed to check the token"
  _t=$(load) || _t=''
  [ -n "$_t" ] || fail "no token saved. Run in your own terminal: sh $(dirname "$0")/token.sh setup"
  valid "$_t" || fail "the saved token does not look like a Slack user token. Run setup again."
  verify "$_t"
}

cmd_headers() {
  _t=$(load) || _t=''
  [ -n "$_t" ] || fail "no token saved. Run in your own terminal: sh $(dirname "$0")/token.sh setup"
  valid "$_t" || fail "the saved token does not look like a Slack user token. Run setup again."
  printf 'Authorization: Bearer %s\n' "$_t"
}

case ${1:-} in
  setup) cmd_setup ;;
  check) cmd_check ;;
  headers) cmd_headers ;;
  forget)
    if forget; then echo "Deleted the saved Slack token ($(store))."; else echo "No saved Slack token found ($(store))."; fi ;;
  where) store ;;
  *) awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 2 ;;
esac
