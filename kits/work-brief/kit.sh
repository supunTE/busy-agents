# Kit definition read by busy-agents.sh (sourced, not run on its own).
# It names the kit, checks this computer, and runs the self-test.

KIT_TITLE="Daily Work Brief"
KIT_SUMMARY="Every weekday morning agents read the work sources you pick (code hosting, issue tracker, team chat; read-only) and publish a one-page brief: the one push for today, top to-dos and new updates, with an archive."

# need VAR "Label" MIN_VERSION "Fix" command [command ...]
kit_checks() {
  need PYTHON "Python 3.9 or newer" 3.9 \
    "Install Python 3.9 or newer from https://www.python.org/downloads/ (or your package manager), then open a new terminal." \
    python3 python
}

# Runs inside the installed kit folder. $1 is an empty temp folder.
# Passes when it exits 0 and its last line matches KIT_TEST_EXPECT.
KIT_TEST_LABEL="Build a sample brief from examples/"
KIT_TEST_EXPECT='brief\.html$'
kit_test() {
  "$PYTHON" scripts/build_brief.py \
    --brief-json examples/brief.sample.json \
    --art-json examples/art.sample.json \
    --out "$1" --no-state
}
