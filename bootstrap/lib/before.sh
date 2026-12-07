# shellcheck shell=bash
# before.sh records the state of the machine before the first setup, so that
# "herdspace uninstall" can put it back: the login shell, the files that the
# setup replaced, and the packages that were installed. common.sh loads this
# file. It defines functions and variables, and runs nothing.
#
# The record is the folder ~/.local/share/herdspace/before:
#   shell          the login shell before the first setup
#   packages       the packages before the first setup, one "KIND<TAB>NAME" line each
#   run-start      the packages at the start of the current run
#   added          the packages that a setup installed, which were not there before
#   files.tsv      "PATH<TAB>BACKUP" for each file or folder of the person that the
#                  setup replaced the first time, with its backup
# A setup from before this record has no folder. The uninstall then does what
# it did before, and says so.

BEFORE_DIR="${STATE_DIR}/before"

# login_shell_now prints the login shell of this account.
login_shell_now() {
  if [ "$(uname -s)" = "Darwin" ]; then
    dscl . -read "/Users/$(id -un)" UserShell 2>/dev/null | awk '{print $2}'
  else
    getent passwd "$(id -un)" 2>/dev/null | cut -d: -f7
  fi
}

# packages_now prints the installed packages, one "KIND<TAB>NAME" line each:
# brew-formula, brew-cask, or apt. It prints nothing for a missing manager.
packages_now() {
  if command -v brew >/dev/null 2>&1; then
    brew list --formula -1 2>/dev/null | sed 's/^/brew-formula\t/'
    brew list --cask -1 2>/dev/null | sed 's/^/brew-cask\t/'
  fi
  if command -v dpkg-query >/dev/null 2>&1; then
    dpkg-query -W -f '${Status}\t${Package}\n' 2>/dev/null | awk -F '\t' '$1 ~ /(install|hold) ok installed$/ {print "apt\t" $2}'
  fi
  return 0
}

# before_add_lines FILE LINES adds each line of LINES to FILE once.
before_add_lines() {
  local file="$1" tmp
  [ -n "$2" ] || return 0
  tmp="$(mktemp)"
  { [ ! -f "$file" ] || cat "$file"; printf '%s\n' "$2"; } | awk 'NF && !seen[$0]++' >"$tmp"
  mv -f "$tmp" "$file"
}

# packages_since FILE prints the packages that are installed now and that are
# not in FILE.
packages_since() {
  packages_now | sort -u | comm -13 <([ ! -f "$1" ] || sort -u "$1") -
}

# save_before_state runs at the start of each setup, before any change. On a
# machine with no setup yet (no manifest), it records the login shell and the
# packages. On each run with a record, it notes the packages at the start, so
# that the end of the run knows which packages the run added. A check
# changes nothing.
save_before_state() {
  local tmp
  [ "$MODE" != "check" ] || return 0
  if [ ! -d "$BEFORE_DIR" ]; then
    [ ! -f "$MANIFEST" ] || return 0
    mkdir -p "$STATE_DIR"
    tmp="$(mktemp -d "${STATE_DIR}/before.XXXXXX")"
    login_shell_now >"${tmp}/shell"
    packages_now | sort -u >"${tmp}/packages"
    : >"${tmp}/files.tsv"
    mv "$tmp" "$BEFORE_DIR"
  fi
  # A run that stopped before its end left run-start. Count what it added.
  [ ! -f "${BEFORE_DIR}/run-start" ] || record_added_packages
  packages_now | sort -u >"${BEFORE_DIR}/run-start.tmp" && mv -f "${BEFORE_DIR}/run-start.tmp" "${BEFORE_DIR}/run-start"
}

# record_added_packages adds the packages that this run installed, and that
# were not there before the first setup, to the list of added packages.
record_added_packages() {
  local new
  [ -d "$BEFORE_DIR" ] && [ -f "${BEFORE_DIR}/run-start" ] || return 0
  new="$(packages_since "${BEFORE_DIR}/run-start" | comm -23 - <(sort -u "${BEFORE_DIR}/packages"))"
  before_add_lines "${BEFORE_DIR}/added" "$new"
  rm -f "${BEFORE_DIR}/run-start"
}

# before_note_backup PATH BACKUP records the backup of a file or a folder of
# the person, the first time that the setup replaces it. A file that the setup
# wrote before has a line in the manifest, so its backup holds no file of the
# person from before the setup, and it gets no line.
before_note_backup() {
  [ -d "$BEFORE_DIR" ] || return 0
  [ -z "$(manifest_get "$1")" ] || return 0
  awk -F '\t' -v d="$1" '$1 == d {found = 1} END {exit !found}' "${BEFORE_DIR}/files.tsv" 2>/dev/null && return 0
  printf '%s\t%s\n' "$1" "$2" >>"${BEFORE_DIR}/files.tsv"
}
