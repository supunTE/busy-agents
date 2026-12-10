#!/bin/sh
# busy-agents: check, copy and test kits from this repo.
# Plain POSIX shell, no dependencies beyond the usual Unix tools.
# Usage: sh busy-agents.sh <command> [kit] [--dir DIR]
# Exit codes: 0 ok, 1 a check or test failed, 2 usage error.

set -u

BA_VERSION=0.2.0
ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
KITS_DIR="$ROOT/kits"
BA_HOME="$HOME/busy-agents"

usage() {
  cat <<'EOF'
busy-agents: check, copy and test kits.

Usage: sh busy-agents.sh <command> [kit] [--dir DIR]

  list                  Kits available
  show <kit>            What the kit needs (prints its kit.json)
  check <kit>           Check this computer for the kit's prerequisites
  add <kit> [--dir D]   Copy the kit to D (default ~/busy-agents/kits/<kit>)
                        and fill its folder path into the prompts
  test <kit> [--dir D]  Run the kit's self-test on the installed copy
  doctor                Re-check every kit installed in ~/busy-agents/kits
  version               Print the tool version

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

source_kit_dir() {
  case $1 in ''|*/*|.*) die "kit name missing or invalid (run: list)" ;; esac
  [ -f "$KITS_DIR/$1/kit.sh" ] || die "no kit named '$1' (run: list)"
  printf '%s\n' "$KITS_DIR/$1"
}

install_dir() {
  _d=${DIR:-$BA_HOME/kits/$1}
  case $_d in
    '~') _d=$HOME ;;
    '~/'*) _d="$HOME/${_d#'~/'}" ;;
  esac
  case $_d in /*) ;; *) _d="$PWD/$_d" ;; esac
  printf '%s\n' "${_d%/}"
}

load_kit() {
  KIT_TITLE='' KIT_SUMMARY='' KIT_TEST_LABEL='Self-test' KIT_TEST_EXPECT='.'
  # shellcheck disable=SC1090
  . "$1/kit.sh"
}

run_checks() {
  CHECK_FAILED=0
  kit_checks
  [ "$CHECK_FAILED" -eq 0 ]
}

# ---- commands --------------------------------------------------------------

cmd_list() {
  for _k in "$KITS_DIR"/*/; do
    _k=${_k%/}
    [ -f "$_k/kit.sh" ] || continue
    (
      load_kit "$_k"
      printf '%s  (%s)\n  %s\n\n' "$(basename "$_k")" "$KIT_TITLE" "$KIT_SUMMARY"
    )
  done
}

cmd_show() {
  _src=$(source_kit_dir "$KIT") || exit 2
  [ -f "$_src/kit.json" ] || die "kit '$KIT' has no kit.json"
  cat "$_src/kit.json"
}

cmd_check() {
  _src=$(source_kit_dir "$KIT") || exit 2
  load_kit "$_src"
  if run_checks; then
    printf '\nAll checks passed.\n'
  else
    printf '\nSome checks failed. Apply the fixes above, then run check again.\n'
    exit 1
  fi
}

cmd_add() {
  _src=$(source_kit_dir "$KIT") || exit 2
  _dest=$(install_dir "$KIT")
  if [ -d "$_dest" ] && [ -n "$(ls -A "$_dest" 2>/dev/null)" ] && [ ! -f "$_dest/kit.sh" ]; then
    die "$_dest is not empty and is not a kit install; choose an empty folder with --dir"
  fi
  mkdir -p "$_dest" || die "cannot create $_dest"
  if [ "$(cd "$_dest" && pwd -P)" = "$(cd "$_src" && pwd -P)" ]; then
    die "the install folder is the kit's own source folder; choose another with --dir"
  fi
  (cd "$_src" && tar --exclude '__pycache__' --exclude '.DS_Store' -cf - .) \
    | (cd "$_dest" && tar -xf -) || die "copy failed"
  printf 'Installed %s at %s\n' "$KIT" "$_dest"

  _esc=$(printf '%s' "$_dest" | sed 's/[\\&|]/\\&/g')
  _filled=$(
    [ -d "$_dest/workflow" ] || exit 0
    find "$_dest/workflow" -type f \( -name '*.md' -o -name '*.json' \) | sort |
      while IFS= read -r _f; do
        grep -q '<KIT_DIR>' "$_f" || continue
        sed "s|<KIT_DIR>|$_esc|g" "$_f" > "$_f.tmp" && mv "$_f.tmp" "$_f"
        printf '  %s\n' "${_f#"$_dest"/}"
      done
  )
  if [ -n "$_filled" ]; then
    printf 'Filled in the kit path in:\n%s\n' "$_filled"
  fi
  printf 'Next: create the workflow (SETUP.md section 5 in the installed folder), then run test.\n'
}

cmd_test() {
  case $KIT in ''|*/*|.*) die "kit name missing or invalid (run: list)" ;; esac
  _dest=$(install_dir "$KIT")
  [ -f "$_dest/kit.sh" ] || die "kit '$KIT' is not installed at $_dest (run: add $KIT)"
  load_kit "$_dest"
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
    rm -rf "$_tmp"
  else
    printf 'FAIL  %s (exit %s)\n' "$KIT_TEST_LABEL" "$_rc"
    printf '%s\n' "$_out" | tail -n 20 | sed 's/^/      /'
    printf 'Test files kept in %s\n' "$_tmp"
    exit 1
  fi
}

cmd_doctor() {
  if [ ! -d "$BA_HOME/kits" ]; then
    printf 'No kits installed in %s/kits\n' "$BA_HOME"
    return 0
  fi
  _bad=0 _any=0
  for _k in "$BA_HOME"/kits/*/; do
    _k=${_k%/}
    [ -f "$_k/kit.sh" ] || continue
    _any=1
    _res=$( load_kit "$_k"; run_checks 2>&1 ) && _ok=1 || _ok=0
    if [ "$_ok" -eq 1 ]; then
      printf 'OK    %s  (%s)\n' "$(basename "$_k")" "$_k"
    else
      _bad=1
      printf 'FIX   %s  (%s)\n' "$(basename "$_k")" "$_k"
      printf '%s\n' "$_res" | grep -v '^PASS' | sed 's/^/      /'
    fi
  done
  [ "$_any" -eq 1 ] || printf 'No kits installed in %s/kits\n' "$BA_HOME"
  [ "$_bad" -eq 0 ] || exit 1
}

# ---- arguments -------------------------------------------------------------

CMD=${1:-help}
[ $# -gt 0 ] && shift
KIT='' DIR=''
while [ $# -gt 0 ]; do
  case $1 in
    --dir) [ $# -ge 2 ] || die "--dir needs a folder"; DIR=$2; shift 2 ;;
    --dir=*) DIR=${1#--dir=}; shift ;;
    -h|--help) CMD=help; shift ;;
    -*) die "unknown option: $1" ;;
    *) [ -z "$KIT" ] || die "too many arguments: $1"; KIT=$1; shift ;;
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
