#!/bin/sh
# busy-agents: check, copy and test kits and apps from this repo.
# Kits are workflows (kits/<name>/kit.sh); apps are small connectors a kit can
# read from when your platform cannot (apps/<name>/app.sh).
# Plain POSIX shell, no dependencies beyond the usual Unix tools.
# Usage: sh busy-agents.sh <command> [name] [--dir DIR]
# Exit codes: 0 ok, 1 a check or test failed, 2 usage error.

set -u

BA_VERSION=0.3.0
ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
KITS_DIR="$ROOT/kits"
APPS_DIR="$ROOT/apps"
BA_HOME="$HOME/busy-agents"

usage() {
  cat <<'EOF'
busy-agents: check, copy and test kits and apps.

Usage: sh busy-agents.sh <command> [name] [--dir DIR]

  list                   Kits and apps available
  show <name>            What it needs (prints its kit.json or app.json)
  check <name>           Check this computer for its prerequisites
  add <name> [--dir D]   Copy it to D (default ~/busy-agents/kits/<name> or
                         ~/busy-agents/apps/<name>) and fill in its folder path
  test <name> [--dir D]  Run its self-test on the installed copy
  doctor                 Re-check everything installed in ~/busy-agents
  version                Print the tool version

Exit codes: 0 ok, 1 a check or test failed, 2 usage error.
EOF
}

die() { printf 'ERROR %s\n' "$*" >&2; exit 2; }

# ---- helpers used by kit.sh files ----------------------------------------

# version_ge A B: true when dotted version A >= B
version_ge() {
  awk -v a="$1" -v b="$2" 'BEGIN {
    n = split(a, x, "."); m = split(b, y, "."); k = (n > m ? n : m)
    for (i = 1; i <= k; i++) {
      xi = x[i] + 0; yi = y[i] + 0
      if (xi > yi) exit 0
      if (xi < yi) exit 1
    }
    exit 0
  }'
}

# need VAR "Label" MIN_VERSION "Fix text" cmd [cmd ...]
# Finds the first command that exists (and is new enough when MIN_VERSION
# is set), stores its name in VAR, prints PASS or FAIL with the fix.
need() {
  _var=$1 _label=$2 _min=$3 _fix=$4
  shift 4
  _found='' _seen='' _out=''
  for _c in "$@"; do
    command -v "$_c" >/dev/null 2>&1 || continue
    _out=$("$_c" --version 2>&1 | head -n 1)
    if [ -z "$_min" ]; then _found=$_c; break; fi
    _ver=$(printf '%s\n' "$_out" | grep -Eo '[0-9]+(\.[0-9]+)+' | head -n 1)
    if [ -n "$_ver" ] && version_ge "$_ver" "$_min"; then _found=$_c; break; fi
    _seen="${_seen:+$_seen, }$_c ${_ver:-unknown version}"
  done
  if [ -n "$_found" ]; then
    eval "$_var=\$_found"
    printf 'PASS  %s: %s\n' "$_label" "$_out"
  else
    printf 'FAIL  %s: %s\n' "$_label" "${_seen:-not found}"
    printf '      fix: %s\n' "$_fix"
    CHECK_FAILED=1
  fi
}

# ---- internals -----------------------------------------------------------

valid_name() {
  case $1 in ''|*/*|.*) die "name missing or invalid (run: list)" ;; esac
}

# resolve NAME: sets TYPE (kit or app) and SRC (its folder in this repo).
resolve() {
  valid_name "$1"
  TYPE='' SRC=''
  if [ -f "$KITS_DIR/$1/kit.sh" ]; then TYPE=kit SRC="$KITS_DIR/$1"; fi
  if [ -f "$APPS_DIR/$1/app.sh" ]; then
    [ -z "$TYPE" ] || die "'$1' is both a kit and an app in this repo"
    TYPE=app SRC="$APPS_DIR/$1"
  fi
  [ -n "$TYPE" ] || die "no kit or app named '$1' (run: list)"
}

install_dir() {
  _d=${DIR:-$BA_HOME/${TYPE}s/$1}
  case $_d in
    '~') _d=$HOME ;;
    '~/'*) _d="$HOME/${_d#'~/'}" ;;
  esac
  case $_d in /*) ;; *) _d="$PWD/$_d" ;; esac
  printf '%s\n' "${_d%/}"
}

# load_def DIR TYPE: source kit.sh or app.sh. App files use APP_* names and
# app_checks/app_test; they are mapped to the KIT_* names used below.
load_def() {
  KIT_TITLE='' KIT_SUMMARY='' KIT_TEST_LABEL='Self-test' KIT_TEST_EXPECT='.'
  if [ "$2" = app ]; then
    APP_TITLE='' APP_SUMMARY='' APP_TEST_LABEL='Self-test' APP_TEST_EXPECT='.'
    # shellcheck disable=SC1090
    . "$1/app.sh"
    KIT_TITLE=$APP_TITLE KIT_SUMMARY=$APP_SUMMARY
    KIT_TEST_LABEL=$APP_TEST_LABEL KIT_TEST_EXPECT=$APP_TEST_EXPECT
    kit_checks() { app_checks; }
    kit_test() { app_test "$@"; }
  else
    # shellcheck disable=SC1090
    . "$1/kit.sh"
  fi
}

run_checks() {
  CHECK_FAILED=0
  kit_checks
  [ "$CHECK_FAILED" -eq 0 ]
}

# ---- commands --------------------------------------------------------------

list_type() {
  _dir=$1 _type=$2 _heading=$3 _first=1
  for _k in "$_dir"/*/; do
    _k=${_k%/}
    [ -f "$_k/$_type.sh" ] || continue
    if [ "$_first" -eq 1 ]; then printf '%s\n\n' "$_heading"; _first=0; fi
    (
      load_def "$_k" "$_type"
      printf '  %s  (%s)\n    %s\n\n' "$(basename "$_k")" "$KIT_TITLE" "$KIT_SUMMARY"
    )
  done
}

cmd_list() {
  list_type "$KITS_DIR" kit 'Kits (workflows your agents run):'
  list_type "$APPS_DIR" app 'Apps (connectors a kit can read from, only for what your platform cannot do):'
}

cmd_show() {
  resolve "$NAME"
  [ -f "$SRC/$TYPE.json" ] || die "'$NAME' has no $TYPE.json"
  cat "$SRC/$TYPE.json"
}

cmd_check() {
  resolve "$NAME"
  load_def "$SRC" "$TYPE"
  if run_checks; then
    printf '\nAll checks passed.\n'
  else
    printf '\nSome checks failed. Apply the fixes above, then run check again.\n'
    exit 1
  fi
}

# fill_path DEST TYPE: write the install folder into the files that name it.
# Kits: <KIT_DIR> in workflow/**/*.md and *.json. Apps: <APP_DIR> in every
# *.md and *.json (guides and connection examples). Scripts find their own
# folder, so they are never edited.
fill_path() {
  _esc=$(printf '%s' "$1" | sed 's/[\\&|]/\\&/g')
  if [ "$2" = app ]; then _slot='<APP_DIR>' _where=$1; else _slot='<KIT_DIR>' _where=$1/workflow; fi
  [ -d "$_where" ] || return 0
  find "$_where" -type f \( -name '*.md' -o -name '*.json' \) | sort |
    while IFS= read -r _f; do
      grep -q "$_slot" "$_f" || continue
      sed "s|$_slot|$_esc|g" "$_f" > "$_f.tmp" && mv "$_f.tmp" "$_f"
      printf '  %s\n' "${_f#"$1"/}"
    done
}

cmd_add() {
  resolve "$NAME"
  _dest=$(install_dir "$NAME")
  if [ -d "$_dest" ] && [ -n "$(ls -A "$_dest" 2>/dev/null)" ] && [ ! -f "$_dest/$TYPE.sh" ]; then
    die "$_dest is not empty and is not a $TYPE install; choose an empty folder with --dir"
  fi
  mkdir -p "$_dest" || die "cannot create $_dest"
  if [ "$(cd "$_dest" && pwd -P)" = "$(cd "$SRC" && pwd -P)" ]; then
    die "the install folder is the $TYPE's own source folder; choose another with --dir"
  fi
  (cd "$SRC" && tar --exclude '__pycache__' --exclude '.DS_Store' -cf - .) \
    | (cd "$_dest" && tar -xf -) || die "copy failed"
  printf 'Installed %s %s at %s\n' "$TYPE" "$NAME" "$_dest"
  _filled=$(fill_path "$_dest" "$TYPE")
  if [ -n "$_filled" ]; then
    printf 'Filled in the folder path in:\n%s\n' "$_filled"
  fi
  if [ "$TYPE" = app ]; then
    printf 'Next: connect it (SETUP.md in the installed folder), then run test.\n'
  else
    printf 'Next: create the workflow (SETUP.md section 5 in the installed folder), then run test.\n'
  fi
}

# The repo decides the type; if the repo no longer has the name, the
# installed copy does.
resolve_installed() {
  valid_name "$1"
  if [ -f "$KITS_DIR/$1/kit.sh" ] || [ -f "$APPS_DIR/$1/app.sh" ]; then
    resolve "$1"
  elif [ -n "$DIR" ]; then
    TYPE=app
    [ -f "$(install_dir "$1")/app.sh" ] || TYPE=kit
  elif [ -f "$BA_HOME/apps/$1/app.sh" ]; then
    TYPE=app
  else
    TYPE=kit
  fi
}

cmd_test() {
  resolve_installed "$NAME"
  _dest=$(install_dir "$NAME")
  [ -f "$_dest/$TYPE.sh" ] || die "$TYPE '$NAME' is not installed at $_dest (run: add $NAME)"
  load_def "$_dest" "$TYPE"
  if ! run_checks; then
    printf '\nFAIL  %s: prerequisites missing, see the fixes above.\n' "$KIT_TEST_LABEL"
    exit 1
  fi
  _tmp=$(mktemp -d 2>/dev/null || mktemp -d -t busy-agents) || die "cannot create a temp folder"
  _tmp=$(cd "$_tmp" && pwd -P)
  _out=$(cd "$_dest" && kit_test "$_tmp" 2>&1)
  _rc=$?
  _last=$(printf '%s\n' "$_out" | tail -n 1)
  if [ "$_rc" -eq 0 ] && printf '%s\n' "$_last" | grep -Eq "$KIT_TEST_EXPECT"; then
    printf 'PASS  %s\n' "$KIT_TEST_LABEL"
    [ "$TYPE" = kit ] || printf '      %s\n' "$_last"
    rm -rf "$_tmp"
  else
    printf 'FAIL  %s (exit %s)\n' "$KIT_TEST_LABEL" "$_rc"
    printf '%s\n' "$_out" | tail -n 20 | sed 's/^/      /'
    printf 'Test files kept in %s\n' "$_tmp"
    exit 1
  fi
}

doctor_type() {
  _type=$1
  for _k in "$BA_HOME/${_type}s"/*/; do
    _k=${_k%/}
    [ -f "$_k/$_type.sh" ] || continue
    _any=1
    _res=$( load_def "$_k" "$_type"; run_checks 2>&1 ) && _ok=1 || _ok=0
    if [ "$_ok" -eq 1 ]; then
      printf 'OK    %s %s  (%s)\n' "$_type" "$(basename "$_k")" "$_k"
    else
      _bad=1
      printf 'FIX   %s %s  (%s)\n' "$_type" "$(basename "$_k")" "$_k"
      printf '%s\n' "$_res" | grep -v '^PASS' | sed 's/^/      /'
    fi
  done
}

cmd_doctor() {
  _bad=0 _any=0
  doctor_type kit
  doctor_type app
  [ "$_any" -eq 1 ] || printf 'Nothing installed in %s\n' "$BA_HOME"
  [ "$_bad" -eq 0 ] || exit 1
}

# ---- arguments -------------------------------------------------------------

CMD=${1:-help}
[ $# -gt 0 ] && shift
NAME='' DIR=''
while [ $# -gt 0 ]; do
  case $1 in
    --dir) [ $# -ge 2 ] || die "--dir needs a folder"; DIR=$2; shift 2 ;;
    --dir=*) DIR=${1#--dir=}; shift ;;
    -h|--help) CMD=help; shift ;;
    -*) die "unknown option: $1" ;;
    *) [ -z "$NAME" ] || die "too many arguments: $1"; NAME=$1; shift ;;
  esac
done

case $CMD in
  list) cmd_list ;;
  show) cmd_show ;;
  check) cmd_check ;;
  add) cmd_add ;;
  test) cmd_test ;;
  doctor) cmd_doctor ;;
  version|--version) printf 'busy-agents %s\n' "$BA_VERSION" ;;
  help|-h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
