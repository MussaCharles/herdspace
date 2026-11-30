# shellcheck shell=bash
# The optional tools: herdspace add, herdspace remove, and the step of the
# setup that offers them and keeps them up to date.
# bin/herdspace and bootstrap/lib/server.sh load this file. It defines
# functions and variables, and runs nothing.
#
# On macOS a tool comes from Homebrew, as the other tools of the setup do. On
# Linux it comes from its release page, and the file must match its checksum
# in tools/versions.tsv. The setup copies that file to the state folder, so
# that herdspace add can use it later.
#
# ${STATE}/tools lists the tools that herdspace installed, one name a line.
# herdspace update, herdspace remove, and herdspace uninstall use that list, so
# they never touch a tool that you installed yourself.

# The tools, and what each one does.
OPTIONAL_TOOLS="lazydocker btop ncdu"

tool_about() {
  case "$1" in
    lazydocker) printf 'A terminal UI for Docker: containers, logs, and stats. The palette opens it from the Docker group.' ;;
    ncdu) printf 'An interactive view of disk use: folders and files from big to small. The palette opens it from the System group.' ;;
    btop) printf 'A live view of the CPU, memory, disks, network, and processes. The palette opens it from the System group.' ;;
  esac
}

tools_state() { printf '%s' "${STATE:-${STATE_DIR:-${HOME}/.local/share/herdspace}}"; }
tools_list_file() { printf '%s/tools' "$(tools_state)"; }

tool_known() { case " ${OPTIONAL_TOOLS} " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }
tool_present() { command -v "$1" >/dev/null 2>&1; }
tool_mine() { grep -qx "$1" "$(tools_list_file)" 2>/dev/null; }

tools_mine() { cat "$(tools_list_file)" 2>/dev/null || true; }

tool_remember() {
  mkdir -p "$(tools_state)"
  tool_mine "$1" || printf '%s\n' "$1" >>"$(tools_list_file)"
}

tool_forget() {
  local file
  file="$(tools_list_file)"
  [ -f "$file" ] || return 0
  grep -vx "$1" "$file" >"${file}.new" || true
  mv "${file}.new" "$file"
}

tools_sha() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f 1; else shasum -a 256 "$1" | cut -d ' ' -f 1; fi; }

tools_arch() {
  case "$(uname -m)" in
    x86_64 | amd64) echo x86_64 ;;
    aarch64 | arm64) echo aarch64 ;;
  esac
}

# tool_pin NAME prints the line of tools/versions.tsv for NAME and this
# processor type: name, version, processor, address, checksum.
tool_pin() {
  awk -F '\t' -v n="$1" -v a="$(tools_arch)" '$1 == n && $3 == a' "$(tools_state)/versions.tsv" 2>/dev/null | head -n 1
}

# tool_current NAME succeeds if the tool has the pinned version (Linux), or if
# Homebrew has it (macOS).
tool_current() {
  if [ "$(uname -s)" = "Darwin" ]; then
    brew list --formula "$1" >/dev/null 2>&1
  else
    local sha
    sha="$(tool_pin "$1" | cut -f5)"
    [ -n "$sha" ] && [ "$(cat "$(tools_state)/installed/$1" 2>/dev/null)" = "$sha" ] && [ -x "${HOME}/.local/bin/$1" ]
  fi
}

# tool_fetch NAME installs the pinned release of NAME to ~/.local/bin (Linux).
tool_fetch() {
  local name="$1" line version url sha tmp file binary
  line="$(tool_pin "$name")"
  [ -n "$line" ] || { printf '  [err]  No pinned release of %s for this processor (%s). Run herdspace update, and try again.\n' "$name" "$(uname -m)" >&2; return 1; }
  version="$(printf '%s' "$line" | cut -f2)"
  url="$(printf '%s' "$line" | cut -f4)"
  sha="$(printf '%s' "$line" | cut -f5)"
  tmp="$(mktemp -d)"
  file="${tmp}/$(basename "$url")"
  printf '  Downloading %s %s.\n' "$name" "$version"
  if ! curl -fsSL --retry 2 --connect-timeout 15 -o "$file" "$url"; then
    rm -rf "$tmp"
    printf '  [err]  Could not download %s.\n' "$url" >&2
    return 1
  fi
  if [ "$(tools_sha "$file")" != "$sha" ]; then
    rm -rf "$tmp"
    printf '  [err]  The checksum of %s does not match. Nothing was installed.\n' "$name" >&2
    return 1
  fi
  mkdir -p "${tmp}/x" "${HOME}/.local/bin" "$(tools_state)/installed"
  tar -xzf "$file" -C "${tmp}/x"
  binary="$(find "${tmp}/x" -type f -name "$name" | head -n 1)"
  [ -n "$binary" ] || { rm -rf "$tmp"; printf '  [err]  The release of %s has no %s file.\n' "$name" "$name" >&2; return 1; }
  install -m 755 "$binary" "${HOME}/.local/bin/${name}"
  printf '%s' "$sha" >"$(tools_state)/installed/${name}"
  rm -rf "$tmp"
  printf '  [ok]   %s %s is in ~/.local/bin.\n' "$name" "$version"
}

# tool_install NAME installs NAME, and adds it to the list of herdspace.
tool_install() {
  if [ "$(uname -s)" = "Darwin" ]; then
    command -v brew >/dev/null 2>&1 || { printf '  [err]  %s comes from Homebrew, and brew is not here.\n' "$1" >&2; return 1; }
    brew install "$1" || return 1
    printf '  [ok]   %s\n' "$1"
  else
    tool_fetch "$1" || return 1
  fi
  tool_remember "$1"
}

# tool_uninstall NAME removes NAME, and drops it from the list of herdspace.
tool_uninstall() {
  if [ "$(uname -s)" = "Darwin" ]; then
    ! brew list --formula "$1" >/dev/null 2>&1 || brew uninstall "$1" || return 1
  else
    rm -f "${HOME}/.local/bin/$1" "$(tools_state)/installed/$1"
  fi
  tool_forget "$1"
}

tools_show() {
  local name state
  printf '  The optional tools:\n\n'
  for name in $OPTIONAL_TOOLS; do
    if tool_mine "$name"; then
      state="added by herdspace"
    elif tool_present "$name"; then
      state="installed, not by herdspace"
    else
      state="not installed"
    fi
    printf '  %-11s %s\n' "$name" "$state"
    printf '  %-11s %s\n' "" "$(tool_about "$name")"
  done
  printf '\n  Add a tool: herdspace add NAME. Remove one: herdspace remove NAME.\n'
}

tools_unknown() {
  printf "  [err]  '%s' is not an optional tool. The tools: %s.\n" "$1" "${OPTIONAL_TOOLS// /, }" >&2
  return 2
}

cmd_add() {
  [ "$#" -gt 0 ] || { tools_show; return 0; }
  local name rc=0
  for name in "$@"; do
    tool_known "$name" || { tools_unknown "$name"; rc=2; continue; }
    if tool_mine "$name" && tool_current "$name"; then
      printf '  %s is added already.\n' "$name"
    elif ! tool_mine "$name" && tool_present "$name"; then
      printf '  %s is installed already, not by herdspace (%s). herdspace uses it, and does not change it.\n' "$name" "$(command -v "$name")"
    else
      tool_install "$name" || rc=1
    fi
  done
  return "$rc"
}

cmd_remove() {
  [ "$#" -gt 0 ] || { printf '  Remove which tool? herdspace remove NAME. The tools that herdspace added: %s\n' "$(tools_mine | tr '\n' ' ')" >&2; return 2; }
  local name rc=0
  for name in "$@"; do
    tool_known "$name" || { tools_unknown "$name"; rc=2; continue; }
    if tool_mine "$name"; then
      tool_uninstall "$name" && printf '  Removed %s.\n' "$name" || rc=1
    elif tool_present "$name"; then
      printf '  herdspace did not install %s (%s), so it stays.\n' "$name" "$(command -v "$name")"
    else
      printf '  %s is not installed.\n' "$name"
    fi
  done
  return "$rc"
}

# tools_keep_current installs the pinned version of each tool on the list.
# herdspace update runs the setup, and the setup runs this.
tools_keep_current() {
  local name rc=0
  for name in $(tools_mine); do
    tool_known "$name" || continue
    tool_current "$name" || tool_install "$name" || rc=1
  done
  return "$rc"
}

# tools_offer asks once for each tool that is not installed. The default is no.
# With --yes or with no terminal, it asks nothing and adds nothing. It records
# that it asked, so a later setup does not ask again.
tools_offer() {
  local name answer asked
  asked="$(tools_state)/tools-asked"
  [ ! -f "$asked" ] || return 0
  if [ "${ASSUME_YES:-0}" = "1" ] || [ ! -t 0 ]; then
    printf '  Optional tools: %s. Add one later with: herdspace add NAME\n' "${OPTIONAL_TOOLS// /, }"
    return 0
  fi
  for name in $OPTIONAL_TOOLS; do
    tool_present "$name" && continue
    printf '  %s: %s\n' "$name" "$(tool_about "$name")"
    printf '  Add %s? [y/N] ' "$name"
    IFS= read -r answer || answer=""
    case "$answer" in y | Y | yes | Yes) tool_install "$name" || true ;; esac
  done
  mkdir -p "$(tools_state)"
  : >"$asked"
  printf '  Add or remove a tool later with: herdspace add, herdspace remove\n'
}
