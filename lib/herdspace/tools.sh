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
# mermaid-cli is an npm package, on Linux and on macOS. lib/herdspace/mermaid-cli
# holds its package.json and package-lock.json: npm ci installs exactly these
# versions in the state folder, and ~/.local/bin/mmdc links to it. Puppeteer
# downloads the headless shell of Chromium to ~/.cache/puppeteer. On Linux, Chromium needs some
# system libraries. herdspace add asks before it installs them with apt-get.
# Puppeteer needs Node.js NODE_FLOOR or newer. When the Node.js of the system
# is older (Node.js 18 on Debian 12 and Ubuntu 24.04), herdspace add downloads
# the pinned Node.js of tools/versions.tsv to the state folder, checks it
# against its checksum, and runs npm and mmdc with it. The system Node.js stays.
#
# ${STATE}/tools lists the tools that herdspace installed, one name a line.
# herdspace update, herdspace remove, and herdspace uninstall use that list, so
# they never touch a tool that you installed yourself.

# TOOLS_FAILED lists the tools that an offer in the setup could not install,
# so that the summary of the setup can show them as failed.
TOOLS_FAILED=""

# The tools, and what each one does.
OPTIONAL_TOOLS="lazydocker btop ncdu mermaid-cli"

# tool_command NAME prints the command of the tool.
tool_command() { case "$1" in mermaid-cli) printf 'mmdc' ;; *) printf '%s' "$1" ;; esac; }

# tool_npm NAME succeeds if NAME is an npm package.
tool_npm() { [ "$1" = mermaid-cli ]; }

# The folder of this file, with the lockfile of each npm tool.
TOOLS_LIB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# tool_npm_version NAME prints the version of NAME in its package.json.
tool_npm_version() {
  sed -n 's/.*"@mermaid-js\/mermaid-cli": *"\([^"]*\)".*/\1/p' "${TOOLS_LIB}/$1/package.json" 2>/dev/null
}

# The system libraries of Chromium on Debian and Ubuntu, for mermaid-cli.
CHROMIUM_LIBS="libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 libasound2 fonts-liberation"

# The setup loads this file with no lib/herdspace/common.sh, so it gets no color.
declare -F hs_paint >/dev/null || hs_paint() { printf '%s' "$2"; }

tool_about() {
  case "$1" in
    lazydocker) printf 'A terminal UI for Docker: containers, logs, and stats. The palette opens it from the Docker group.' ;;
    ncdu) printf 'An interactive view of disk use: folders and files from big to small. The palette opens it from the System group.' ;;
    btop) printf 'A live view of the CPU, memory, disks, network, and processes. The palette opens it from the System group.' ;;
    mermaid-cli) printf 'Draws the Mermaid diagrams of a Markdown file in hopen --read. It needs Node.js, and takes about 800 MB: its npm packages and a copy of Chromium.' ;;
  esac
}

tools_state() { printf '%s' "${STATE:-${STATE_DIR:-${HOME}/.local/share/herdspace}}"; }
tools_list_file() { printf '%s/tools' "$(tools_state)"; }

tool_known() { case " ${OPTIONAL_TOOLS} " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }
tool_present() { command -v "$(tool_command "$1")" >/dev/null 2>&1; }
tool_mine() { grep -qx "$1" "$(tools_list_file)" 2>/dev/null; }

# tool_floor NAME prints the oldest version that the palette supports, or
# nothing. ncdu 1.x has no -t option, which the palette uses.
tool_floor() { case "$1" in ncdu) printf '2.5' ;; esac; }

# tool_version NAME prints the version of the NAME on the PATH, such as 1.18.
tool_version() {
  local flag=--version
  [ "$1" = ncdu ] && flag=-v
  "$(tool_command "$1")" "$flag" 2>/dev/null | grep -Eo '[0-9]+(\.[0-9]+)+' | head -n 1
}

# tool_old NAME succeeds if a NAME that herdspace did not add is older than
# its floor. herdspace add then puts a new copy in ~/.local/bin, for this user
# only, and the old copy stays.
tool_old() {
  local floor version
  floor="$(tool_floor "$1")"
  [ -n "$floor" ] && tool_present "$1" && ! tool_mine "$1" || return 1
  version="$(tool_version "$1")"
  [ -n "$version" ] || return 1
  [ "$(printf '%s\n%s\n' "$version" "$floor" | sort -t . -k 1,1n -k 2,2n -k 3,3n | head -n 1)" != "$floor" ]
}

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
  if tool_npm "$1"; then
    [ -f "${TOOLS_LIB}/$1/package-lock.json" ] &&
      [ "$(cat "$(tools_state)/installed/$1" 2>/dev/null)" = "$(tool_npm_stamp "$1")" ] &&
      [ -x "${HOME}/.local/bin/$(tool_command "$1")" ]
  elif [ "$(uname -s)" = "Darwin" ]; then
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
  if ! tool_download "$url" "$file"; then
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

# tool_download URL FILE downloads URL to FILE. It tries 4 times, because
# curl --retry does not retry an odd error code of GitHub.
tool_download() {
  local attempt
  for attempt in 1 2 3 4; do
    curl -fsSL --connect-timeout 15 -o "$2" "$1" && return 0
    [ "$attempt" -lt 4 ] && sleep $((attempt * 5))
  done
  return 1
}

# chromium_libs_missing prints the libraries of CHROMIUM_LIBS that dpkg does
# not have, by the name that apt knows. Ubuntu 24.04 renamed some of them, for
# example libasound2 to libasound2t64.
chromium_libs_missing() {
  local lib
  command -v dpkg-query >/dev/null 2>&1 || return 0
  local status policy
  # Keep each output in a variable: with pipefail, grep -q can stop the pipe
  # early, and the check then fails at random.
  for lib in $(chromium_packages); do
    status="$(dpkg-query -W -f '${Status}\n' "$lib" "${lib}t64" 2>/dev/null || true)"
    case "$status" in *"install ok installed"*) continue ;; esac
    policy="$(apt-cache policy "${lib}t64" 2>/dev/null || true)"
    case "$policy" in
      *"Candidate: "[0-9]*) printf '%st64 ' "$lib" ;;
      *) printf '%s ' "$lib" ;;
    esac
  done
}

# chromium_packages prints the packages that Chromium needs. Google publishes
# no Chromium for Linux on ARM, so there the Chromium of Debian comes with
# its libraries.
chromium_packages() {
  if [ "$(tools_arch)" = aarch64 ]; then printf 'chromium fonts-liberation'; else printf '%s' "$CHROMIUM_LIBS"; fi
}

# system_chromium prints the Chromium of the system, on Linux on ARM.
system_chromium() {
  local path
  for path in /usr/bin/chromium /usr/bin/chromium-browser; do
    # The chromium-browser of Ubuntu is a script that installs a snap.
    [ -x "$path" ] && ! grep -q snap "$path" 2>/dev/null && { printf '%s' "$path"; return 0; }
  done
  return 1
}

# chromium_libs installs the missing libraries of Chromium with apt-get, after
# a question. With no terminal, or with no, it prints the command.
chromium_libs() {
  local missing answer sudo=""
  [ "$(uname -s)" = "Linux" ] || return 0
  missing="$(chromium_libs_missing)"
  [ -n "$missing" ] || return 0
  [ "$(id -u)" = 0 ] || sudo="sudo "
  if [ "$(tools_arch)" = aarch64 ] && grep -qx 'ID=ubuntu' /etc/os-release 2>/dev/null && ! system_chromium >/dev/null; then
    printf '  [warn] Ubuntu on ARM has Chromium only as a snap, which mmdc cannot use. The reader shows the source of each diagram.\n'
    return 0
  fi
  printf '  mmdc needs these system packages for Chromium: %s\n' "$missing"
  if [ "${ASSUME_YES:-0}" = "1" ] || [ -t 0 ]; then
    answer=y
    if [ "${ASSUME_YES:-0}" != "1" ]; then
      printf '  Install them now with %sapt-get? [Y/n] ' "$sudo"
      IFS= read -r answer || answer="n"
    fi
    case "$answer" in n | N | no | No) ;; *)
      # shellcheck disable=SC2086
      # No questions of apt, and no screen of needrestart, for this command only.
      ${sudo}env DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1 apt-get install -y --no-install-recommends $missing && return 0 ;;
    esac
  fi
  printf '  [todo] Install them later: %sapt-get install -y --no-install-recommends %s\n' "$sudo" "$missing"
}

# The oldest Node.js that Puppeteer accepts, for mermaid-cli.
NODE_FLOOR=22.12

# node_ok PROGRAM succeeds if the Node.js PROGRAM is NODE_FLOOR or newer.
node_ok() {
  local version
  version="$("$1" --version 2>/dev/null || true)"
  version="${version#v}"
  [ -n "$version" ] || return 1
  [ "$(printf '%s\n%s\n' "$version" "$NODE_FLOOR" | sort -t . -k 1,1n -k 2,2n -k 3,3n | head -n 1)" = "$NODE_FLOOR" ]
}

# node_own_needed succeeds if mermaid-cli needs the Node.js of herdspace: on
# Linux, when the system has no Node.js NODE_FLOOR or newer.
node_own_needed() {
  [ "$(uname -s)" = Linux ] || return 1
  local node
  node="$(command -v node 2>/dev/null || true)"
  [ -z "$node" ] || ! node_ok "$node"
}

# node_own_dir prints the folder of the pinned Node.js of herdspace.
node_own_dir() { printf '%s/node/%s' "$(tools_state)" "$(tool_pin node | cut -f2)"; }

# tool_npm_stamp NAME prints what installed/NAME holds when NAME is current:
# the checksum of its lockfile, and the version of the Node.js of herdspace
# when NAME runs with it.
tool_npm_stamp() {
  local stamp
  stamp="$(tools_sha "${TOOLS_LIB}/$1/package-lock.json")"
  if node_own_needed; then stamp="${stamp} node-$(tool_pin node | cut -f2)"; fi
  printf '%s' "$stamp"
}

# node_fetch installs the pinned Node.js to the state folder, after a check of
# its checksum, and removes the older ones that herdspace installed.
node_fetch() {
  local line version url sha tmp file dir
  # The folder comes from a variable, not $(tools_state): a Ctrl-C can stop
  # a $(...), and bash then runs rm with an empty folder name.
  local st="${STATE:-${STATE_DIR:-${HOME}/.local/share/herdspace}}"
  line="$(tool_pin node)"
  [ -n "$line" ] || { printf '  [err]  No pinned Node.js for this processor (%s). Run herdspace update, and try again.\n' "$(uname -m)" >&2; return 1; }
  version="$(printf '%s' "$line" | cut -f2)"
  url="$(printf '%s' "$line" | cut -f4)"
  sha="$(printf '%s' "$line" | cut -f5)"
  dir="$(tools_state)/node/${version}"
  if [ -x "${dir}/bin/node" ] && node_ok "${dir}/bin/node"; then return 0; fi
  tmp="$(mktemp -d)"
  file="${tmp}/$(basename "$url")"
  printf '  Downloading Node.js %s for mermaid-cli, because Puppeteer needs Node.js %s or newer.\n' "$version" "$NODE_FLOOR"
  if ! tool_download "$url" "$file"; then
    rm -rf "$tmp"
    printf '  [err]  Could not download %s.\n' "$url" >&2
    return 1
  fi
  if [ "$(tools_sha "$file")" != "$sha" ]; then
    rm -rf "$tmp"
    printf '  [err]  The checksum of Node.js %s does not match. Nothing was installed.\n' "$version" >&2
    return 1
  fi
  rm -rf "${st}/node"
  mkdir -p "$dir"
  if ! tar -xzf "$file" -C "$dir" --strip-components 1 || ! node_ok "${dir}/bin/node"; then
    rm -rf "$tmp" "${st}/node"
    printf '  [err]  Node.js %s does not run on this system.\n' "$version" >&2
    return 1
  fi
  rm -rf "$tmp"
}

# tool_npm_install NAME installs the npm packages of NAME in the state folder,
# with npm ci and the lockfile in lib/herdspace/NAME, and links its command
# in ~/.local/bin. npm ci checks each package against its checksum in the
# lockfile. Puppeteer downloads only the headless shell of Chromium.
tool_npm_install() {
  local name="$1" src dir cmd lock version node_bin="" node
  if node_own_needed; then
    node_fetch || return 1
    node_bin="$(node_own_dir)/bin"
  else
    node="$(command -v node 2>/dev/null || true)"
    if [ -z "$node" ] || ! node_ok "$node"; then
      printf '  [err]  %s needs Node.js %s or newer. Update Node.js (on macOS: brew upgrade node), and try again.\n' "$name" "$NODE_FLOOR" >&2
      return 1
    fi
    command -v npm >/dev/null 2>&1 || { printf '  [err]  %s needs npm, which comes with Node.js. Run herdspace update, and try again.\n' "$name" >&2; return 1; }
  fi
  src="${TOOLS_LIB}/${name}"
  lock="${src}/package-lock.json"
  [ -f "$lock" ] || { printf '  [err]  No lockfile for %s in %s. Run herdspace update, and try again.\n' "$name" "$src" >&2; return 1; }
  cmd="$(tool_command "$name")"
  version="$(tool_npm_version "$name")"
  chromium_libs
  dir="$(tools_state)/npm/${name}"
  rm -rf "$dir"
  mkdir -p "$dir" "${HOME}/.local/bin" "$(tools_state)/installed"
  cp "${src}/package.json" "$lock" "$dir/"
  local skip=false browser="" config
  if [ "$(uname -s)" = Linux ] && [ "$(tools_arch)" = aarch64 ]; then
    skip=true  # No Chromium of Google for Linux on ARM: use the one of the system.
    browser="$(system_chromium || true)"
  fi
  # Puppeteer unpacks the zip file of Chromium with the unzip of the system.
  if [ "$skip" = false ] && [ "$(uname -s)" = Linux ] && ! command -v unzip >/dev/null 2>&1; then
    rm -rf "$dir"
    printf '  [err]  Puppeteer needs unzip to unpack Chromium. Install it (sudo apt-get install unzip), and try again.\n' >&2
    return 1
  fi
  printf '  npm installs %s %s and its packages, and Puppeteer downloads Chromium. This can take a few minutes.\n' "$name" "$version"
  if ! (cd "$dir" && { [ -z "$node_bin" ] || PATH="${node_bin}:${PATH}"; } &&
    PUPPETEER_CHROME_SKIP_DOWNLOAD=true PUPPETEER_CHROME_HEADLESS_SHELL_SKIP_DOWNLOAD="$skip" npm ci --no-audit --no-fund --loglevel=error); then
    rm -rf "$dir"
    printf '  [err]  npm could not install %s.\n' "$name" >&2
    return 1
  fi
  # The settings of Puppeteer: the Chromium of the system on ARM, and no
  # sandbox for root, because Chromium does not start as root with it.
  config="{"
  [ -z "$browser" ] || config="${config}\"executablePath\": \"${browser}\", "
  if [ "$(id -u)" = 0 ]; then config="${config}\"args\": [\"--no-sandbox\"]"; else config="${config}\"args\": []"; fi
  printf '%s}\n' "$config" >"${dir}/puppeteer.json"
  rm -f "${HOME}/.local/bin/${cmd}"
  # With the Node.js of herdspace, the command runs with it, not with the
  # node of the PATH.
  local run="\"${dir}/node_modules/.bin/${cmd}\""
  [ -z "$node_bin" ] || run="\"${node_bin}/node\" ${run}"
  printf '#!/bin/sh\n# herdspace: %s with the settings of Puppeteer for this machine.\nexec %s -p "%s" "$@"\n' \
    "$name" "$run" "${dir}/puppeteer.json" >"${HOME}/.local/bin/${cmd}"
  chmod 755 "${HOME}/.local/bin/${cmd}"
  # npm ci succeeds when the download of Chromium failed, because the
  # postinstall of Puppeteer only warns. Draw one diagram to find out.
  if ! tool_npm_check "$name" "${HOME}/.local/bin/${cmd}"; then
    # The path comes from a parameter, not from $(...), which a Ctrl-C can leave empty.
    rm -rf "$dir" "${HOME}/.local/bin/${cmd}" "${STATE:-${STATE_DIR:-${HOME}/.local/share/herdspace}}/installed/${name}"
    printf '  [warn] %s is not ready: its Chromium did not download or does not start, so it cannot draw a diagram.\n' "$name" >&2
    printf '         Try again with: herdspace add %s\n' "$name" >&2
    printf '         The reader shows the source of each diagram until then.\n' >&2
    return 1
  fi
  tool_npm_stamp "$name" >"$(tools_state)/installed/${name}"
  printf '  [ok]   %s %s: %s is in ~/.local/bin.\n' "$name" "$version" "$cmd"
}

# tool_npm_check NAME COMMAND draws a one-line diagram to a temporary file with
# COMMAND, which starts the Chromium of Puppeteer. It succeeds only when the
# file has a picture. It stops after two minutes (perl alarm; macOS has no timeout).
tool_npm_check() {
  local work rc=0
  work="$(mktemp -d "${TMPDIR:-/tmp}/herdspace-check.XXXXXX")" || return 1
  printf 'graph LR\n  A --> B\n' >"${work}/in.mmd"
  if command -v perl >/dev/null 2>&1; then
    perl -e 'alarm shift; exec @ARGV or die "cannot run $ARGV[0]\n"' 120 "$2" -i "${work}/in.mmd" -o "${work}/out.svg" >/dev/null 2>&1 </dev/null || rc=1
  else
    "$2" -i "${work}/in.mmd" -o "${work}/out.svg" >/dev/null 2>&1 </dev/null || rc=1
  fi
  [ "$rc" -eq 0 ] && [ -s "${work}/out.svg" ] || rc=1
  rm -rf "$work"
  return "$rc"
}

# tool_install NAME installs NAME, and adds it to the list of herdspace.
tool_install() {
  if tool_npm "$1"; then
    tool_npm_install "$1" || return 1
  elif [ "$(uname -s)" = "Darwin" ]; then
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
  local cmd st="${STATE:-${STATE_DIR:-${HOME}/.local/share/herdspace}}"
  if tool_npm "$1"; then
    cmd="$(tool_command "$1")"
    # A Ctrl-C can stop the $(...) and leave cmd empty: then rm must not get the whole folder.
    [ -n "$cmd" ] || return 1
    rm -rf "${st}/npm/$1" "${st}/node" "${HOME}/.local/bin/${cmd}" "${st}/installed/$1"
    printf '  The copy of Chromium in ~/.cache/puppeteer stays, because other programs can use it. To free the space, remove that folder.\n'
  elif [ "$(uname -s)" = "Darwin" ]; then
    ! brew list --formula "$1" >/dev/null 2>&1 || brew uninstall "$1" || return 1
  else
    rm -f "${HOME}/.local/bin/$1" "${st}/installed/$1"
  fi
  tool_forget "$1"
}

tools_show() {
  local name state
  printf '  %s\n\n' "$(hs_paint title 'The optional tools')"
  for name in $OPTIONAL_TOOLS; do
    if tool_mine "$name"; then
      state="$(hs_paint good 'added by herdspace')"
    elif tool_old "$name"; then
      state="$(hs_paint warn "$(tool_version "$name") is installed, older than $(tool_floor "$name"). herdspace add ${name} adds a new one for you")"
    elif tool_present "$name"; then
      state="$(hs_paint good 'installed, not by herdspace')"
    else
      state="$(hs_paint dim 'not installed')"
    fi
    printf '  %s %s\n' "$(hs_paint name "$(printf '%-11s' "$name")")" "$state"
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
    elif tool_old "$name"; then
      printf '  %s %s (%s) is older than %s. herdspace adds a new one to ~/.local/bin, for you only. The old one stays.\n' "$name" "$(tool_version "$name")" "$(command -v "$(tool_command "$name")")" "$(tool_floor "$name")"
      tool_install "$name" || rc=1
    elif ! tool_mine "$name" && tool_present "$name"; then
      printf '  %s is installed already, not by herdspace (%s). herdspace uses it, and does not change it.\n' "$name" "$(command -v "$(tool_command "$name")")"
    else
      tool_install "$name" || rc=1
    fi
  done
  return "$rc"
}

cmd_remove() {
  [ "$#" -gt 0 ] || { printf '  Remove which tool? herdspace remove NAME (also: neovim, if an older herdspace installed it). The tools that herdspace added: %s\n' "$(tools_mine | tr '\n' ' ')" >&2; return 2; }
  local name rc=0
  for name in "$@"; do
    # Neovim is not an optional tool. Older releases of herdspace installed it.
    if [ "$name" = neovim ]; then
      neovim_command || rc=1
      continue
    fi
    tool_known "$name" || { tools_unknown "$name"; rc=2; continue; }
    if tool_mine "$name"; then
      tool_uninstall "$name" && printf '  Removed %s.\n' "$name" || rc=1
    elif tool_present "$name"; then
      printf '  herdspace did not install %s (%s), so it stays.\n' "$name" "$(command -v "$(tool_command "$name")")"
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
  # A step that could not finish shows as failed in the summary, not as done.
  # shellcheck disable=SC2034  # PART_RESULT is read by run_part in bootstrap/lib/run.sh.
  [ "$rc" -eq 0 ] || PART_RESULT=failed
  return "$rc"
}

# tools_offer VERSION asks about each tool that is not installed, or that is
# too old, one time for each new version of herdspace. The default is no.
# tools-asked holds the version of the last questions, so a second setup of
# the same version asks nothing. A setup from the repository has no version,
# and asks one time. With no terminal, it asks nothing and adds nothing.
tools_offer() {
  local version="${1:-}" name answer asked new=""
  case "$version" in "" | @*@) version="repository" ;; esac
  asked="$(tools_state)/tools-asked"
  [ "$(head -n 1 "$asked" 2>/dev/null)" != "$version" ] || return 0
  for name in $OPTIONAL_TOOLS; do
    tool_present "$name" && ! tool_old "$name" && continue
    new="${new:+${new} }${name}"
  done
  if [ -z "$new" ]; then
    mkdir -p "$(tools_state)"
    printf '%s\n' "$version" >"$asked"
    return 0
  fi
  if [ "${ASSUME_YES:-0}" = "1" ] || [ ! -t 0 ]; then
    printf '  Optional tools: %s. Add one later with: herdspace add NAME\n' "${new// /, }"
    return 0
  fi
  for name in $new; do
    printf '  %s: %s\n' "$name" "$(tool_about "$name")"
    if tool_old "$name"; then
      printf '  %s %s is installed, but the palette needs %s or newer.\n' "$name" "$(tool_version "$name")" "$(tool_floor "$name")"
      printf '  Add a new %s to ~/.local/bin, for you only? The old one stays. [y/N] ' "$name"
    else
      printf '  Add %s? [y/N] ' "$name"
    fi
    IFS= read -r answer || answer=""
    case "$answer" in y | Y | yes | Yes) tool_install "$name" || TOOLS_FAILED="${TOOLS_FAILED:+${TOOLS_FAILED} }${name}" ;; esac
  done
  mkdir -p "$(tools_state)"
  printf '%s\n' "$version" >"$asked"
  printf '  The setup asks again after the next update. Add or remove a tool now with: herdspace add, herdspace remove\n'
}
