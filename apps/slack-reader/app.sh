# App definition read by busy-agents.sh (sourced, not run on its own).
# It names the app, checks this computer, and runs the self-test.

APP_TITLE="Slack Reader"
APP_SUMMARY="Read-only Slack for your agents through your own small Slack app: channels, private channels, direct messages and files you can see. The token is typed into a hidden prompt or your platform's settings, never a chat."

app_checks() {
  need NODE "Node.js 18 or newer" 18 \
    "Install Node.js 18 or newer from https://nodejs.org (or: brew install node), then open a new terminal." \
    node /opt/homebrew/bin/node /usr/local/bin/node
  need NPX "npx (comes with Node.js)" "" \
    "Reinstall Node.js from https://nodejs.org; npx comes with it." \
    npx /opt/homebrew/bin/npx /usr/local/bin/npx
  need CURL "curl" "" \
    "Install curl with your package manager (macOS has it built in)." \
    curl
}

# Runs inside the installed app folder. $1 is an empty temp folder.
# Always checks the read-only guard offline. If a token is saved here, also
# checks it with Slack and lists Slack's tools (reads no messages).
APP_TEST_LABEL="Read-only guard, and the saved token if there is one"
APP_TEST_EXPECT='^PASS read-only guard works'
app_test() {
  sh ./selftest.sh "$1"
}
