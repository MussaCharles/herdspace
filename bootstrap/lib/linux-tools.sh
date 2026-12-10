#!/usr/bin/env bash
# Installs tools from their release pages. Each file must match its checksum in
# tools/versions.tsv. tools/update-versions.sh writes that file.

# run_root runs a command as root, with sudo when this account is not root.
run_root() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  else
    sudo "$@"
  fi
}

# apt_errors LOG shows the error lines of an apt log, or its last lines if it has
# none, for example after a wrong sudo password.
apt_errors() {
  { grep '^E:' "$1" || tail -n 5 "$1"; } | head -n 5 | ui_indent >&2 || true
}

# wait_for_apt waits up to 10 minutes while another apt-get, apt, or dpkg
# runs, for example one of a setup that stopped, or an automatic update.
# apt-get fails at once on the lock of another one.
wait_for_apt() {
  local i p name busy said=0
  for i in $(seq 1 120); do
    busy=""
    for p in /proc/[0-9]*/comm; do
      name="$(cat "$p" 2>/dev/null)" || continue
      case "$name" in apt-get | apt | dpkg | unattended-upgr) busy="$name"; break ;; esac
    done
    [ -n "$busy" ] || return 0
    [ "$said" -eq 1 ] || info "Waiting for another ${busy} to end."
    said=1
    [ "$i" -lt 120 ] || return 0
    sleep 5
  done
}

# apt_install NAME... installs the packages that are missing, and shows each
# package as apt sets it up. It never upgrades a package that is already
# installed, because on a shared server other accounts can use it.
# NEEDRESTART_SUSPEND=1 stops the apt hook of needrestart (Ubuntu) for these
# commands only: it shows no screen about a pending kernel or the services to
# restart, and the settings of the system stay as they are.
# apt-get update reads every package source of the machine, also the sources
# that herdspace does not use. If one of them fails, the lists of the others
# are still new, so the step warns and goes on.
apt_install() {
  local log name missing=()
  for name in "$@"; do
    apt_ready "$name" || missing+=("$name")
  done
  [ "${#missing[@]}" -gt 0 ] || return 0
  set -- "${missing[@]}"
  log="$(mktemp)"
  wait_for_apt
  info "Updating the package lists (apt-get update)."
  if ! run_root env DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1 apt-get update -q >"$log" 2>&1; then
    warn "apt-get update failed, for example for a package source that herdspace does not use. The setup goes on with the package lists that it has:"
    apt_errors "$log"
  fi
  # A setup or an apt-get that stopped in the middle leaves dpkg half done, and
  # then apt-get refuses to install. Finish the work of dpkg first.
  if [ -n "$(ls -A /var/lib/dpkg/updates 2>/dev/null)" ] || dpkg --audit 2>/dev/null | grep -q .; then
    info "An earlier install stopped in the middle. Finishing it (dpkg --configure -a)."
    run_root env DEBIAN_FRONTEND=noninteractive dpkg --configure -a >"$log" 2>&1 || apt_errors "$log"
  fi
  info "Installing: $*"
  if ! apt_install_run "$log" "$@"; then
    # A mirror in the middle of a sync can answer 404 for a package that its
    # lists still name (a CI job failed so, with no other cause). New lists
    # name the new files, so read them again once, and try once more.
    if grep -q 'Failed to fetch\|Unable to fetch some archives' "$log"; then
      apt_errors "$log"
      warn "A package did not download. The package mirror can be in the middle of a sync. Reading the package lists again, and trying once more."
      sleep "${HS_APT_RETRY_WAIT:-10}"
      wait_for_apt
      run_root env DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1 apt-get update -q >"$log" 2>&1 || apt_errors "$log"
      apt_install_run "$log" "$@" && { rm -f "$log"; return 0; }
    fi
    apt_errors "$log"
    rm -f "$log"
    die "apt-get could not install the packages. Fix or turn off the package source in the errors above, and run the setup again."
  fi
  rm -f "$log"
}

# apt_install_run LOG NAME... runs apt-get install, shows each package as apt
# sets it up, and keeps the whole output in LOG.
apt_install_run() {
  local log="$1"
  shift
  run_root env DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1 apt-get install -y -q --no-install-recommends --no-upgrade "$@" 2>&1 |
    tee "$log" | awk '/^Setting up / { print "Set up " $3; fflush() }' | ui_indent
}

# link_debian_tools adds the usual names of two tools. Debian names them batcat and fdfind.
link_debian_tools() {
  mkdir -p "${HOME}/.local/bin"
  have batcat && ln -sfn "$(command -v batcat)" "${HOME}/.local/bin/bat"
  have fdfind && ln -sfn "$(command -v fdfind)" "${HOME}/.local/bin/fd"
  export PATH="${HOME}/.local/bin:${PATH}"
}

login_shell_ready() {
  have zsh && [ "$(getent passwd "$(id -un)" | cut -d: -f7)" = "$(command -v zsh)" ]
}

set_login_shell_zsh() {
  local zsh_path old files="" f
  zsh_path="$(command -v zsh)"
  old="$(getent passwd "$(id -un)" | cut -d: -f7)"
  case "$old" in
    */bash)
      for f in .bashrc .bash_profile .bash_aliases .profile; do
        [ ! -f "${HOME}/${f}" ] || files="${files} ~/${f}"
      done
      warn "The login shell changes from bash to zsh. zsh does not read your bash files:${files:- none}."
      info "To use your bash aliases in zsh, see ${HS_DOC_BASE}/docs/setup.md#bash-aliases-in-zsh"
      ;;
  esac
  if run_root chsh -s "$zsh_path" "$(id -un)"; then
    # The uninstall sets the shell back only when the setup changed it.
    [ ! -d "$BEFORE_DIR" ] || : >"${BEFORE_DIR}/shell-set"
  else
    warn "Could not change the login shell. Run: chsh -s ${zsh_path}"
  fi
}

# apt_ready NAME... exits 0 if each package is installed.
# apt_ready NAME... is true when each package is installed. A package that is
# held (apt-mark hold) is installed too.
apt_ready() {
  local name
  for name in "$@"; do
    dpkg-query -W -f '${Status}' "$name" 2>/dev/null | grep -Eq '^(install|hold) ok installed$' || return 1
  done
}

# package_commands NAME prints the commands that the setup needs from a
# package: words that must all work, and "a|b" when one of a or b is enough.
# A package with no command, for example ca-certificates, prints nothing.
package_commands() {
  case "$1" in
    ripgrep) echo rg ;;
    fd-find) echo 'fd|fdfind' ;;
    bat) echo 'bat|batcat' ;;
    nodejs) echo node ;;
    build-essential) echo 'cc|gcc make' ;;
    imagemagick) echo 'magick|convert' ;;
    git | curl | zsh | python3 | tar | gzip | unzip | npm) echo "$1" ;;
  esac
}

# commands_work WORD... is true when each word of package_commands works.
commands_work() {
  local word alt ok
  for word in "$@"; do
    ok=0
    for alt in ${word//|/ }; do have "$alt" && { ok=1; break; }; done
    [ "$ok" -eq 1 ] || return 1
  done
}

# skip_other_sources NAME... prints each package that apt must install. It
# leaves out a package that is not installed when its commands already work,
# because they come from another source, for example Node.js from NodeSource or
# nvm, bat or fd from a GitHub .deb, or ripgrep from cargo. A system package
# can conflict with such a source, and then apt stops the whole step. On
# standard error, it names each package that it left out.
skip_other_sources() {
  local name spec
  for name in "$@"; do
    spec="$(package_commands "$name")"
    # shellcheck disable=SC2086 # The words of spec must split.
    if [ -n "$spec" ] && ! apt_ready "$name" && commands_work $spec; then
      printf '%s\n' "$name" >&2
    else
      printf '%s\n' "$name"
    fi
  done
}

linux_arch() {
  case "$(uname -m)" in
    x86_64 | amd64) echo x86_64 ;;
    aarch64 | arm64) echo aarch64 ;;
    *) die "This processor type has no release files: $(uname -m)" ;;
  esac
}

release_tool_line() {
  awk -F '\t' -v n="$1" -v a="$(linux_arch)" '$1 == n && $3 == a' "${REPO_ROOT}/tools/versions.tsv"
}

release_tool_binary() {
  case "$1" in
    git-delta) echo delta ;;
    ghostty-*) echo ghostty ;;
    *) echo "$1" ;;
  esac
}

release_tool_ready() {
  local name="$1" sha marker
  sha="$(release_tool_line "$name" | cut -f5)"
  marker="${STATE_DIR}/installed/${name}"
  [ -n "$sha" ] && [ -f "$marker" ] && [ "$(cat "$marker")" = "$sha" ] && have "$(release_tool_binary "$name")"
}

# install_bin FILE NAME puts the program FILE in ~/.local/bin/NAME with one
# rename, so that a setup that stops leaves the old or the new program.
install_bin() {
  install -m 755 "$1" "${HOME}/.local/bin/.${2}.hs-tmp.$$"
  mv -f "${HOME}/.local/bin/.${2}.hs-tmp.$$" "${HOME}/.local/bin/${2}"
}

# install_release_tool NAME installs one tool for this processor type.
install_release_tool() {
  local name="$1" line version url sha marker tmp file
  line="$(release_tool_line "$name")"
  [ -n "$line" ] || die "tools/versions.tsv has no entry for ${name} on $(linux_arch)."
  version="$(printf '%s' "$line" | cut -f2)"
  url="$(printf '%s' "$line" | cut -f4)"
  sha="$(printf '%s' "$line" | cut -f5)"
  marker="${STATE_DIR}/installed/${name}"
  tmp="$(mktemp -d)"
  file="${tmp}/$(basename "$url")"
  info "Downloading ${name} ${version}."
  # GitHub can answer a download with an odd error code for a short time, for
  # example 618, and curl --retry does not retry such a code. Try 4 times.
  local attempt
  for attempt in 1 2 3 4; do
    curl -fsSL --connect-timeout 15 -o "$file" "$url" && break
    [ "$attempt" -lt 4 ] || die "Could not download ${url}."
    warn "The download of ${name} failed. Trying again in $((attempt * 5)) seconds."
    sleep $((attempt * 5))
  done
  printf '%s  %s\n' "$sha" "$file" | sha256sum -c --status - || die "The checksum of ${name} does not match."
  mkdir -p "${HOME}/.local/bin"
  case "$name" in
    herdr)
      install_bin "$file" herdr
      ;;
    ghostty-*)
      chmod 644 "$file"
      run_root env DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1 apt-get install -y -qq --no-install-recommends "$file" >/dev/null
      ;;
    *)
      local binary="$name"
      [ "$name" = "git-delta" ] && binary="delta"
      tar -xzf "$file" -C "$tmp"
      install_bin "$(find "$tmp" -type f -name "$binary" | head -n 1)" "$binary"
      ;;
  esac
  mkdir -p "$(dirname "$marker")"
  printf '%s' "$sha" >"$marker"
  rm -rf "$tmp"
  ok "${name} ${version}"
}

# setup_release_tools NAME... installs each tool that is missing or out of date.
setup_release_tools() {
  local name
  for name in "$@"; do
    run_part "$name" release_tool_ready install_release_tool "$name"
  done
}

ghostty_codename() { (. /etc/os-release && printf '%s' "${VERSION_CODENAME:-}"); }

ghostty_candidate() { apt-cache policy ghostty 2>/dev/null | awk '/Candidate:/ {print $2}'; }

ghostty_has_community_package() {
  awk -F '\t' -v n="ghostty-$(ghostty_codename)" '$1 == n {found = 1} END {exit !found}' "${REPO_ROOT}/tools/versions.tsv"
}

# ghostty_available exits 0 if this system has a Ghostty package.
ghostty_available() {
  have ghostty && return 0
  local candidate
  candidate="$(ghostty_candidate)"
  { [ -n "$candidate" ] && [ "$candidate" != "(none)" ]; } || ghostty_has_community_package
}

# install_ghostty uses the package of the system if it has one. Otherwise it
# uses a community package with a pinned checksum.
install_ghostty() {
  local candidate
  candidate="$(ghostty_candidate)"
  if [ -n "$candidate" ] && [ "$candidate" != "(none)" ]; then
    apt_install ghostty
  else
    install_release_tool "ghostty-$(ghostty_codename)"
  fi
}
