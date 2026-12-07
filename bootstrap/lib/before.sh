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
#   packages-unknown  a package manager could not list its packages at the first setup,
#                  so no package counts as added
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
# It fails when a package manager cannot list its packages: an empty list
# would make each package look new, and the uninstall would then offer to
# remove packages that were there before the setup.
packages_now() {
  local out rc=0
  if command -v brew >/dev/null 2>&1; then
    if out="$(brew list --formula -1 2>/dev/null)"; then
      [ -z "$out" ] || printf '%s\n' "$out" | sed 's/^/brew-formula\t/'
    else
      rc=1
    fi
    if out="$(brew list --cask -1 2>/dev/null)"; then
      [ -z "$out" ] || printf '%s\n' "$out" | sed 's/^/brew-cask\t/'
    else
      rc=1
    fi
  fi
  if command -v dpkg-query >/dev/null 2>&1; then
    if out="$(dpkg-query -W -f '${Status}\t${Package}\n' 2>/dev/null)"; then
      printf '%s\n' "$out" | awk -F '\t' '$1 ~ /(install|hold) ok installed$/ {print "apt\t" $2}'
    else
      rc=1
    fi
  fi
  return "$rc"
}

# packages_list FILE writes the sorted list of the packages to FILE, or fails
# and writes no FILE when a package manager cannot list its packages.
packages_list() {
  local raw
  raw="$(packages_now)" || return 1
  printf '%s\n' "$raw" | awk 'NF' | sort -u >"$1"
}

# before_add_lines FILE LINES adds each line of LINES to FILE once.
before_add_lines() {
  local file="$1" tmp
  [ -n "$2" ] || return 0
  tmp="$(mktemp)"
  { [ ! -f "$file" ] || cat "$file"; printf '%s\n' "$2"; } | awk 'NF && !seen[$0]++' >"$tmp"
  mv -f "$tmp" "$file"
}

# packages_since FILE NOW prints the packages in the list NOW that are not in FILE.
packages_since() {
  sort -u "$2" | comm -13 <([ ! -f "$1" ] || sort -u "$1") -
}

# save_before_state runs at the start of each setup, before any change. On a
# machine with no setup yet (no manifest), it records the login shell and the
# packages. On each run with a record, it notes the packages at the start, so
# that the end of the run knows which packages the run added. A check
# changes nothing. When a package manager cannot list its packages, the
# record says so (packages-unknown), and no package counts as added: the
# uninstall then removes no package.
save_before_state() {
  local tmp
  [ "$MODE" != "check" ] || return 0
  if [ ! -d "$BEFORE_DIR" ]; then
    [ ! -f "$MANIFEST" ] || return 0
    mkdir -p "$STATE_DIR"
    tmp="$(mktemp -d "${STATE_DIR}/before.XXXXXX")"
    login_shell_now >"${tmp}/shell" || true
    if ! packages_list "${tmp}/packages"; then
      : >"${tmp}/packages"
      : >"${tmp}/packages-unknown"
    fi
    : >"${tmp}/files.tsv"
    mv "$tmp" "$BEFORE_DIR"
  fi
  [ ! -f "${BEFORE_DIR}/packages-unknown" ] || return 0
  # One list of the packages now. A run that stopped before its end left
  # run-start: count what it added from the same list that becomes the new
  # run-start, so that a package that its apt-get, still running, installs
  # in between counts too. With no list, the old run-start stays.
  packages_list "${BEFORE_DIR}/run-start.tmp" || { rm -f "${BEFORE_DIR}/run-start.tmp"; return 0; }
  [ ! -f "${BEFORE_DIR}/run-start" ] || record_added_packages "${BEFORE_DIR}/run-start.tmp"
  mv -f "${BEFORE_DIR}/run-start.tmp" "${BEFORE_DIR}/run-start"
}

# record_added_packages [NOW] adds the packages that this run installed (up to
# the list NOW), and that were not there before the first setup, to the list
# of added packages. With no list, it adds nothing, and run-start stays for
# the next run.
record_added_packages() {
  local new now="${1:-}" own=""
  [ -d "$BEFORE_DIR" ] && [ -f "${BEFORE_DIR}/run-start" ] || return 0
  [ ! -f "${BEFORE_DIR}/packages-unknown" ] || return 0
  if [ -z "$now" ]; then
    now="$(mktemp)"
    own="$now"
    packages_list "$now" || { rm -f "$now"; return 0; }
  fi
  new="$(packages_since "${BEFORE_DIR}/run-start" "$now" | comm -23 - <(sort -u "${BEFORE_DIR}/packages"))"
  [ -z "$own" ] || rm -f "$own"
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

# ---------- a setup that stopped before its end
# The run marker exists while a setup runs. A setup that stops, for example
# with Ctrl-C, a lost connection, or an error, leaves it, and the next run
# sees it and cleans up first.
RUN_MARK="${STATE_DIR}/run-in-progress"

# hs_tmp_dirs prints the folders where a setup writes files, and so where a
# stopped setup can leave a temporary file.
hs_tmp_dirs() {
  {
    printf '%s\n' "$HOME" "$STATE_DIR"
    [ ! -f "$MANIFEST" ] || awk -F '\t' '{ sub(/\/[^\/]*$/, "", $1); print $1 }' "$MANIFEST"
    # The folders of the setup, also below them: a stop in the first file of
    # a folder leaves a temporary file before the manifest names the folder.
    find "${HOME}/.config" "${HOME}/.local/bin" "${HOME}/.local/lib/herdspace" "${HOME}/.local/lib/hopen" \
      "${HOME}/Library/LaunchAgents" "${HOME}/Library/Application Support/lazygit" -maxdepth 4 -type d 2>/dev/null
  } | sort -u
}

# clean_partial_run removes what a stopped setup left: the temporary files
# next to the files that it wrote, a half-made record of the machine, and the
# manifest lines of files that it did not write. A file of yours stays.
clean_partial_run() {
  local dir line manifest_tmp file dest
  # git_pin (bootstrap/lib/tools.sh) reads this, and removes the lock files that a stop in git left.
  # shellcheck disable=SC2034 # git_pin reads it.
  HS_LAST_RUN_STOPPED=1
  while IFS= read -r dir; do
    [ -d "$dir" ] || continue
    while IFS= read -r file; do
      # A complete new file whose hash is in the manifest stopped just before
      # its rename. The setup had decided to write it, so finish the rename.
      dest="${file%.hs-tmp.*}"
      dest="$(dirname "$file")/$(basename "$dest" | sed 's/^\.//')"
      case "$file" in
        *.hs-tmp.*)
          if [ -n "$(manifest_get "$dest")" ] && [ "$(manifest_get "$dest")" = "$(file_sha "$file")" ]; then
            mv -f "$file" "$dest"
            continue
          fi
          ;;
      esac
      rm -f "$file"
    done < <(find "$dir" -maxdepth 1 -type f \( -name '.*.hs-tmp.*' -o -name '.*.hs-new' \) 2>/dev/null)
  done < <(hs_tmp_dirs)
  find "$STATE_DIR" -maxdepth 1 -type d -name 'before.??????' -exec rm -rf {} + 2>/dev/null || true
  rm -rf "${HOME}/.local/opt/neovim.hs-new"
  rm -f "${BEFORE_DIR}/run-start.tmp" "${RUN_MARK}.tmp"
  if [ -f "$MANIFEST" ]; then
    manifest_tmp="$(hs_tmp "$MANIFEST")"
    while IFS= read -r line; do
      dir="${line%%$'\t'*}"
      if [ -e "$dir" ] || [ -L "$dir" ]; then printf '%s\n' "$line"; fi
    done <"$MANIFEST" >"$manifest_tmp"
    mv -f "$manifest_tmp" "$MANIFEST"
  fi
  return 0
}

# start_run_mark writes the run marker. When the last setup stopped before
# its end, it says so and cleans up first. A check changes nothing, and lists
# the stopped setup as work to do.
start_run_mark() {
  if [ "$MODE" = "check" ]; then
    [ ! -f "$RUN_MARK" ] || [ -n "${HS_SCAN:-}" ] || note_todo "the last setup, from $(cat "$RUN_MARK"), stopped before its end. Run the setup again to finish it"
    return 0
  fi
  if [ -f "$RUN_MARK" ]; then
    warn "The last setup, from $(cat "$RUN_MARK"), stopped before its end. This run cleans up after it and finishes the setup."
    clean_partial_run
  fi
  # bash runs no EXIT trap for a signal with no trap of its own, so each
  # signal prints the message too. A signal can come while the EXIT trap
  # runs, so run_stopped prints only once.
  trap 'run_stopped' EXIT
  trap 'run_stopped; exit 130' INT
  trap 'run_stopped; exit 143' TERM
  trap 'run_stopped; exit 129' HUP
  mkdir -p "$STATE_DIR"
  date '+%Y-%m-%d %H:%M' >"${RUN_MARK}.tmp" && mv -f "${RUN_MARK}.tmp" "$RUN_MARK"
}

# run_stopped runs when the setup ends. While the run marker still exists, the
# setup stopped before its end, so it says how to finish or undo it.
RUN_STOPPED_SAID=0
run_stopped() {
  local un="herdspace"
  [ -f "$RUN_MARK" ] && [ "$RUN_STOPPED_SAID" -eq 0 ] || return 0
  [ -x "${HOME}/.local/bin/herdspace" ] || un="${REPO_ROOT}/bin/herdspace"
  warn "The setup stopped before its end. Run the same command again to finish it."
  warn "To undo what it did, run: ${un} uninstall --check, and then: ${un} uninstall"
  # The flag goes up after the message: a signal can cut this function, and
  # its own trap must then print the message. A rare second copy does no harm.
  RUN_STOPPED_SAID=1
}

# end_run_mark removes the run marker at the end of a setup.
end_run_mark() { rm -f "$RUN_MARK"; }
