#!/bin/sh
# busy-agents: check, copy, test and update kits and apps from this repo.
# Kits are workflows (kits/<name>/kit.sh); apps are small connectors a kit can
# read from when your platform cannot (apps/<name>/app.sh).
# Plain POSIX shell, no dependencies beyond the usual Unix tools.
# Usage: sh busy-agents.sh <command> [name] [--dir DIR]
# Exit codes: 0 ok, 1 a check or test failed, 2 usage error.

set -u

BA_VERSION=0.4.0
ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
KITS_DIR="$ROOT/kits"
APPS_DIR="$ROOT/apps"
BA_HOME="$HOME/busy-agents"
RECORD=.busy-agents              # install record inside each installed folder
REGISTRY="$BA_HOME/.installed"   # installs made with --dir, one folder per line

usage() {
  cat <<'EOF'
busy-agents: check, copy, test and update kits and apps.

Usage: sh busy-agents.sh <command> [name] [--dir DIR]

  list                   Kits and apps available, with their versions
  show <name>            What it needs (prints its kit.json or app.json)
  check <name>           Check this computer for its prerequisites
  add <name> [--dir D]   Copy it to D (default ~/busy-agents/kits/<name> or
                         ~/busy-agents/apps/<name>) and fill in its folder path
  test <name> [--dir D]  Run its self-test on the installed copy
  updates                What is new for everything installed (changes nothing)
  update <name> [--dir D]
                         Back up the installed copy, then bring it to the
                         newest version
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

# type_of DIR: kit, app or nothing
type_of() {
  if [ -f "$1/kit.sh" ]; then echo kit; elif [ -f "$1/app.sh" ]; then echo app; fi
}

# version_of DIR TYPE: the "version" in its kit.json or app.json
version_of() {
  _v=$(sed -n 's/^[[:space:]]*"version"[[:space:]]*:[[:space:]]*"\([0-9][0-9.]*\)".*/\1/p' "$1/$2.json" 2>/dev/null | head -n 1)
  printf '%s\n' "${_v:-0}"
}

# have_of DIR TYPE: the version installed in DIR (from its record if it has one)
have_of() {
  _v=$(sed -n 's/^version=//p' "$1/$RECORD" 2>/dev/null | head -n 1)
  if [ -n "$_v" ]; then printf '%s\n' "$_v"; else version_of "$1" "$2"; fi
}

# name_of DIR: the name it was installed as (its folder name without a record)
name_of() {
  _n=$(sed -n 's/^name=//p' "$1/$RECORD" 2>/dev/null | head -n 1)
  printf '%s\n' "${_n:-$(basename "$1")}"
}

# installed_dirs: every installed folder, one per line
installed_dirs() {
  for _i in "$BA_HOME"/kits/*/ "$BA_HOME"/apps/*/; do
    [ -z "$(type_of "${_i%/}")" ] || printf '%s\n' "${_i%/}"
  done
  [ -f "$REGISTRY" ] || return 0
  sort -u "$REGISTRY" | while IFS= read -r _i; do
    [ -z "$(type_of "$_i")" ] || printf '%s\n' "$_i"
  done
}

# files_in DIR: the files a kit or app ships, as relative paths
files_in() {
  (cd "$1" && find . -type f ! -path '*/__pycache__/*' ! -name .DS_Store ! -name "$RECORD" | sed 's|^\./||' | sort)
}

# sum_of FILE: checksum and size, without the name
sum_of() { cksum < "$1" | awk '{ print $1 "-" $2 }'; }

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
      printf '  %s %s  (%s)\n    %s\n\n' "$(basename "$_k")" "$(version_of "$_k" "$_type")" "$KIT_TITLE" "$KIT_SUMMARY"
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

# copy_in DEST: copy SRC to DEST, fill in the folder path (the files it
# touched are left in FILLED), write the install record, and remember the
# folder when it is not the default one.
copy_in() {
  (cd "$SRC" && tar --exclude '__pycache__' --exclude '.DS_Store' --exclude "$RECORD" -cf - .) \
    | (cd "$1" && tar -xf -) || die "copy failed"
  FILLED=$(fill_path "$1" "$TYPE")
  {
    printf 'name=%s\ntype=%s\nversion=%s\n' "$NAME" "$TYPE" "$(version_of "$SRC" "$TYPE")"
    printf 'commit=%s\n' "$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
    printf 'installed=%s\n' "$(date +%Y-%m-%d)"
    files_in "$SRC" | while IFS= read -r _f; do
      printf 'file %s %s\n' "$(sum_of "$1/$_f")" "$_f"
    done
  } > "$1/$RECORD.tmp" && mv "$1/$RECORD.tmp" "$1/$RECORD" || die "cannot write $1/$RECORD"
  if [ "$1" != "$BA_HOME/${TYPE}s/$NAME" ]; then
    mkdir -p "$BA_HOME" && { grep -Fqx "$1" "$REGISTRY" 2>/dev/null || printf '%s\n' "$1" >> "$REGISTRY"; }
  fi
}

# refresh DEST: replace an installed copy, without losing anything.
# The old copy is saved in BACKUP first. Files the user edited keep their
# edit when the new version did not change them; otherwise the new file is
# used and the user is told where their version is. Files the kit does not
# ship (the user's own) are never touched.
refresh() {
  _old=$(have_of "$1" "$TYPE")
  _base="$BA_HOME/backups/$NAME-$_old-$(date +%Y%m%d-%H%M%S)"
  BACKUP=$_base _i=1
  while [ -e "$BACKUP" ]; do _i=$((_i + 1)); BACKUP="$_base-$_i"; done
  mkdir -p "$BACKUP" || die "cannot create $BACKUP"
  (cd "$1" && tar --exclude '__pycache__' -cf - .) | (cd "$BACKUP" && tar -xf -) \
    || die "backup failed, nothing was changed"
  files_in "$1" | while IFS= read -r _f; do
    cmp -s "$1/$_f" "$BACKUP/$_f" || { echo bad; break; }
  done | grep -q bad && die "backup is not complete, nothing was changed"
  printf 'Backup of the old copy: %s\n' "$BACKUP"

  copy_in "$1"

  if [ -f "$BACKUP/$RECORD" ]; then
    sed -n 's/^file //p' "$BACKUP/$RECORD" | while IFS= read -r _line; do
      _sum=${_line%% *} _f=${_line#* }
      if [ ! -f "$SRC/$_f" ]; then
        [ -f "$1/$_f" ] && rm -f "$1/$_f" && printf '  removed  %s\n' "$_f"
        continue
      fi
      [ -f "$BACKUP/$_f" ] || continue
      [ "$(sum_of "$BACKUP/$_f")" = "$_sum" ] && continue
      if [ "$(sum_of "$1/$_f")" = "$_sum" ]; then
        cp -p "$BACKUP/$_f" "$1/$_f" && printf '  KEPT     %s  (your edit; the new version did not change this file)\n' "$_f"
      elif ! cmp -s "$BACKUP/$_f" "$1/$_f"; then
        printf '  MERGE    %s  (you edited it and the new version changed it; yours is in the backup)\n' "$_f"
      fi
    done
  else
    printf '  NOTE     no install record, so your own edits cannot be told apart; compare with the backup\n'
  fi
  files_in "$SRC" | while IFS= read -r _f; do
    if [ ! -f "$BACKUP/$_f" ]; then
      printf '  new      %s\n' "$_f"
    elif ! cmp -s "$BACKUP/$_f" "$1/$_f"; then
      printf '  changed  %s\n' "$_f"
    fi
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
  _ver=$(version_of "$SRC" "$TYPE")
  if [ -f "$_dest/$TYPE.sh" ]; then
    [ "$(name_of "$_dest")" = "$NAME" ] || [ ! -f "$_dest/$RECORD" ] \
      || die "$_dest already holds $(name_of "$_dest"); choose another folder with --dir"
    _have=$(have_of "$_dest" "$TYPE")
    [ "$_have" = "$_ver" ] || die "$NAME $_have is already installed at $_dest (run: updates, then update $NAME)"
    refresh "$_dest"
  else
    copy_in "$_dest"
  fi
  printf 'Installed %s %s %s at %s\n' "$TYPE" "$NAME" "$_ver" "$_dest"
  if [ -n "$FILLED" ]; then
    printf 'Filled in the folder path in:\n%s\n' "$FILLED"
  fi
  if [ "$TYPE" = app ]; then
    printf 'Next: connect it (SETUP.md in the installed folder), then run test.\n'
  else
    printf 'Next: create the workflow (SETUP.md section 5 in the installed folder), then run test.\n'
  fi
}

# news_since DIR VERSION: the parts of DIR/CHANGELOG.md newer than VERSION.
# Commit links are shortened to the commit number.
news_since() {
  [ -f "$1/CHANGELOG.md" ] || { printf '(no changelog)\n'; return 0; }
  awk -v have="$2" '
    function newer(a, b,   x, y, n, m, k, i) {
      n = split(a, x, "."); m = split(b, y, "."); k = (n > m ? n : m)
      for (i = 1; i <= k; i++) {
        if (x[i] + 0 > y[i] + 0) return 1
        if (x[i] + 0 < y[i] + 0) return 0
      }
      return 0
    }
    /^## [0-9]/ { show = newer($2, have); if (show) print substr($0, 4); next }
    show && NF
  ' "$1/CHANGELOG.md" | sed 's/\[\([^]]*\)\]([^)]*)/\1/g'
}

cmd_updates() {
  _any=0 _new=0
  while IFS= read -r _k; do
    [ -n "$_k" ] || continue
    _any=1
    _t=$(type_of "$_k") _n=$(name_of "$_k")
    _have=$(have_of "$_k" "$_t") _s="$ROOT/${_t}s/$_n"
    if [ ! -f "$_s/$_t.sh" ]; then
      printf 'GONE    %s %s %s is no longer in the repo; your copy stays as it is  (%s)\n\n' "$_t" "$_n" "$_have" "$_k"
      continue
    fi
    _latest=$(version_of "$_s" "$_t")
    if version_ge "$_have" "$_latest"; then
      printf 'OK      %s %s %s is up to date  (%s)\n\n' "$_t" "$_n" "$_have" "$_k"
      continue
    fi
    _new=$((_new + 1))
    printf 'UPDATE  %s %s %s -> %s  (%s)\n' "$_t" "$_n" "$_have" "$_latest" "$_k"
    news_since "$_s" "$_have" | sed 's/^/  /'
    if [ "$_k" = "$BA_HOME/${_t}s/$_n" ]; then
      printf '  Run: update %s\n\n' "$_n"
    else
      printf '  Run: update %s --dir "%s"\n\n' "$_n" "$_k"
    fi
  done <<EOF
$(installed_dirs)
EOF
  if [ "$_any" -eq 0 ]; then
    printf 'Nothing installed in %s\n' "$BA_HOME"
  else
    printf 'Updates available: %s\n' "$_new"
  fi
}

cmd_update() {
  resolve "$NAME"
  _dest=$(install_dir "$NAME")
  [ -f "$_dest/$TYPE.sh" ] || die "$TYPE '$NAME' is not installed at $_dest (run: updates to see what is, or add $NAME)"
  [ "$(cd "$_dest" && pwd -P)" != "$(cd "$SRC" && pwd -P)" ] || die "that is the $TYPE's own source folder"
  [ ! -f "$_dest/$RECORD" ] || [ "$(name_of "$_dest")" = "$NAME" ] || die "$_dest holds $(name_of "$_dest"), not $NAME"
  _have=$(have_of "$_dest" "$TYPE") _latest=$(version_of "$SRC" "$TYPE")
  if version_ge "$_have" "$_latest"; then
    printf '%s %s is already up to date (%s)\n' "$TYPE" "$NAME" "$_have"
    return 0
  fi
  refresh "$_dest"
  printf 'Updated %s %s %s -> %s at %s\n' "$TYPE" "$NAME" "$_have" "$_latest" "$_dest"
  if [ "$TYPE" = app ]; then
    printf 'Next: follow "After updating" in its CHANGELOG.md, restart the connection, then run test.\n'
  else
    printf 'Next: follow "After updating" in its CHANGELOG.md (the workflow on your platform has its own copy of the prompts), then run test.\n'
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

cmd_doctor() {
  _bad=0 _any=0
  while IFS= read -r _k; do
    [ -n "$_k" ] || continue
    _any=1
    _t=$(type_of "$_k")
    _what="$_t $(name_of "$_k") $(have_of "$_k" "$_t")"
    if _res=$( load_def "$_k" "$_t"; run_checks 2>&1 ); then
      printf 'OK    %s  (%s)\n' "$_what" "$_k"
    else
      _bad=1
      printf 'FIX   %s  (%s)\n' "$_what" "$_k"
      printf '%s\n' "$_res" | grep -v '^PASS' | sed 's/^/      /'
    fi
  done <<EOF
$(installed_dirs)
EOF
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
  updates) cmd_updates ;;
  update) cmd_update ;;
  doctor) cmd_doctor ;;
  version|--version) printf 'busy-agents %s\n' "$BA_VERSION" ;;
  help|-h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
