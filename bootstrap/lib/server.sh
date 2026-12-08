#!/usr/bin/env bash
# Steps that are the same on a Linux server and on a macOS server.

STARTED_SERVER=0
# The integrations of Herdr 0.9.5, by their name in "herdr integration".
AGENTS="claude codex pi omp opencode hermes copilot cursor grok devin droid kimi kilo qodercli qwen letta mastracode antigravity-cli"

HERDR_CONFIG_BEFORE=""

setup_server_files() {
  local lazygit_dir="$1"
  HERDR_CONFIG_BEFORE="$(file_sha "${HOME}/.config/herdr/config.toml" 2>/dev/null || true)"
  install_herdr_config
  install_file "${REPO_ROOT}/config/lazygit/config.yml" "${lazygit_dir}/config.yml"
  # The modules of hopen go first, so that a new hopen never runs without them.
  install_tree "${REPO_ROOT}/lib/hopen" "${HOME}/.local/lib/hopen"
  # The bash modules of an older hopen, which the Python package replaced.
  prune_tree "${REPO_ROOT}/lib/hopen" "${HOME}/.local/lib/hopen"
  install_file "${REPO_ROOT}/bin/hopen" "${HOME}/.local/bin/hopen" 755
  save_hopen_python
  install_file "${REPO_ROOT}/bin/herdr-update-check" "${HOME}/.local/bin/herdr-update-check" 755
  install_tree "${REPO_ROOT}/config/templates" "${HOME}/.config/hopen/templates"
}

# save_hopen_python writes the path of a Python 3.11 or later to
# ~/.local/share/herdspace/python. bin/hopen starts that Python, so that an
# older python3 that comes first on PATH does not run hopen. A pyenv shim can
# start another Python in each folder, so the file gets the real program of
# the Python behind the shim.
save_hopen_python() {
  local py file="${STATE_DIR}/python"
  [ "$MODE" != "check" ] || return 0
  py="$(find_python)" || { rm -f "$file"; return 0; }
  case "$py" in */shims/*) py="$("$py" -I -c 'import sys; print(sys.executable)' 2>/dev/null)" || return 0 ;; esac
  [ "$(cat "$file" 2>/dev/null)" = "$py" ] && return 0
  mkdir -p "$STATE_DIR"
  printf '%s\n' "$py" >"${file}.tmp" && mv -f "${file}.tmp" "$file"
}

# shellcheck source=lib/herdspace/herdrconf.sh
source "${REPO_ROOT}/lib/herdspace/herdrconf.sh"
# shellcheck source=lib/herdspace/prefix.sh
source "${REPO_ROOT}/lib/herdspace/prefix.sh"
# shellcheck source=lib/herdspace/tools.sh
source "${REPO_ROOT}/lib/herdspace/tools.sh"
# shellcheck source=lib/herdspace/neovim.sh
source "${REPO_ROOT}/lib/herdspace/neovim.sh"

# install_herdr_config installs the Herdr configuration. The choices of the
# person stay: the prefix ("herdspace prefix"), the theme, and the accent
# color. The setup writes them into a copy of config/herdr/config.toml, and
# installs the copy.
install_herdr_config() {
  local src="${REPO_ROOT}/config/herdr/config.toml" copy
  copy="$(mktemp)"
  if ! hc_render "$src" "$copy"; then
    rm -f "$copy"
    install_file "$src" "${HOME}/.config/herdr/config.toml"
    return
  fi
  KNOWN_SRC="$src" install_file "$copy" "${HOME}/.config/herdr/config.toml"
  rm -f "$copy"
  info "Your Herdr choices stay: $(hc_saved_list). See: herdspace prefix, herdspace theme, herdspace color"
}

# Neovim is not part of herdspace any more: the viewer of hopen reads, and the
# editor of the person edits. An update from a release that installed Neovim
# removes what that setup installed, and nothing else. See lib/herdspace/neovim.sh.
# KEEP_NEOVIM=1 (--keep-neovim) or --keep-existing skips the removal.
keep_neovim() { [ "${KEEP_NEOVIM:-0}" = "1" ] || [ "$MODE" = "keep" ]; }

# neovim_retired succeeds when no file of the herdspace Neovim is left, or when
# the person keeps it.
neovim_retired() { keep_neovim || ! nv_pending; }

retire_neovim() {
  info "herdspace no longer needs Neovim: the viewer reads, and your own editor edits. This removes what an older herdspace installed (not a Neovim or a configuration of yours):"
  # shellcheck disable=SC2034 # run_part in bootstrap/lib/run.sh reads it.
  neovim_remove || PART_RESULT=failed
  neovim_stays
}

# note_neovim_kept says once that herdspace no longer needs Neovim, for a
# person who keeps the Neovim that an older herdspace installed.
note_neovim_kept() {
  [ "$MODE" != "check" ] && keep_neovim && nv_pending || return 0
  [ ! -f "${STATE_DIR}/neovim-note" ] || return 0
  info "The Neovim that an older herdspace installed stays, because you asked. herdspace no longer needs it. To remove it, run: herdspace remove neovim"
  mkdir -p "$STATE_DIR"
  : >"${STATE_DIR}/neovim-note"
}

server_answers() {
  case "$(herdr workspace list 2>/dev/null)" in
    *workspace_list*) return 0 ;;
    *) return 1 ;;
  esac
}

# ensure_server starts a server for the setup steps. It never stops one that
# was already running, because a stop closes every pane.
ensure_server() {
  server_answers && return 0
  nohup herdr server >/dev/null 2>&1 &
  disown
  STARTED_SERVER=1
  local _try
  for _try in $(seq 1 40); do
    server_answers && return 0
    sleep 0.25
  done
  die "The Herdr server did not start."
}

# plugin_pids SOCKET prints the process ids of the programs that plugins of the
# Herdr server on SOCKET started, for example Auto Title. Herdr starts a plugin
# once and forgets it: a server that stops leaves its plugin running, and the
# plugin only leaves when a new server takes over the same socket. So the
# match is exact: the program lives in the plugin folder next to the socket,
# and its environment names that socket. Another session of the same home has
# the same plugin folder and another socket, so its plugins never match.
plugin_pids() {
  local _socket="$1" _real _dir _pid _env
  [ -n "$_socket" ] || return 0
  # Herdr shows a program of a plugin with the real path of its folder, and a
  # folder can be a link (on macOS, /tmp is a link to /private/tmp), so match
  # both forms of the path.
  _dir="$(dirname "$_socket")"
  _real="$(cd "$_dir" 2>/dev/null && pwd -P)"
  [ -n "$_real" ] || _real="$_dir"
  ps -axo pid=,command= 2>/dev/null |
    awk -v a="${_dir}/plugins/" -v b="${_real}/plugins/" '{ c = $0; sub(/^ *[0-9]+ +/, "", c); if (index(c, a) == 1 || index(c, b) == 1) print $1 }' |
    while read -r _pid; do
      if [ -r "/proc/${_pid}/environ" ]; then
        _env="$(tr '\0' '\n' <"/proc/${_pid}/environ" 2>/dev/null)"
      else
        _env="$(ps eww -p "$_pid" 2>/dev/null | tr ' ' '\n')"
      fi
      case "
${_env}
" in
        *"
HERDR_SOCKET_PATH=${_socket}
"* | *"
HERDR_SOCKET_PATH=${_real}/${_socket##*/}
"*) echo "$_pid" ;;
      esac
    done
}

# stop_plugin_programs SOCKET stops the plugin programs that plugin_pids finds:
# a stop signal first, and a kill for one that is still there after 5 seconds.
stop_plugin_programs() {
  local _pids _pid _try
  _pids="$(plugin_pids "$1")"
  [ -n "$_pids" ] || return 0
  for _pid in $_pids; do kill "$_pid" 2>/dev/null || true; done
  for _try in $(seq 1 20); do
    _pids="$(plugin_pids "$1")"
    [ -n "$_pids" ] || return 0
    sleep 0.25
  done
  for _pid in $_pids; do kill -KILL "$_pid" 2>/dev/null || true; done
}

stop_setup_server() {
  [ "$STARTED_SERVER" = "1" ] || return 0
  local _socket
  _socket="$(herdr status 2>/dev/null | sed -n 's/^ *socket: //p' | head -1)"
  herdr server stop >/dev/null 2>&1 || true
  local _try
  for _try in $(seq 1 40); do
    server_answers || break
    sleep 0.25
  done
  stop_plugin_programs "$_socket"
  STARTED_SERVER=0
}

auto_title_ready() {
  have herdr || return 1
  case "$(herdr plugin list 2>/dev/null)" in
    *herdr.auto-title*) return 0 ;;
    *) return 1 ;;
  esac
}

install_auto_title() {
  ensure_server
  herdr plugin install kryptamine/herdr-auto-title --ref "$AUTO_TITLE_REF" -y >/dev/null
  herdr plugin action invoke restart --plugin herdr.auto-title >/dev/null || warn "Auto Title did not start. It starts with the next server."
}

# agent_folder prints the folder that an agent program creates at its first start.
# agent_commands NAME prints the commands of an agent, as the integration
# registry of Herdr 0.9.5 names them. One of them is enough.
agent_commands() {
  case "$1" in
    cursor) echo "cursor-agent" ;;
    kilo) echo "kilo kilo-code" ;;
    qodercli) echo "qodercli qoder qoderclicn qodercn" ;;
    antigravity-cli) echo "agy" ;;
    *) echo "$1" ;;
  esac
}

# agent_found NAME is true when a command of the agent is on the PATH.
agent_found() {
  local cmd
  for cmd in $(agent_commands "$1"); do
    have "$cmd" && return 0
  done
  return 1
}

# agent_folder NAME prints the configuration folder that the integration of
# Herdr needs. The agent makes it at its first start. The folders and the
# variables come from the integration docs of Herdr.
agent_folder() {
  local config="${XDG_CONFIG_HOME:-${HOME}/.config}"
  case "$1" in
    claude) echo "${CLAUDE_CONFIG_DIR:-${HOME}/.claude}" ;;
    codex) echo "${CODEX_HOME:-${HOME}/.codex}" ;;
    pi) echo "${HOME}/.pi/agent/extensions" ;;
    omp) echo "${HOME}/.omp/agent" ;;
    opencode) echo "${HOME}/.config/opencode" ;;
    hermes) echo "${HERMES_HOME:-${HOME}/.hermes}" ;;
    copilot) echo "${COPILOT_HOME:-${HOME}/.copilot}" ;;
    cursor) echo "${CURSOR_CONFIG_DIR:-${HOME}/.cursor}" ;;
    grok) echo "${GROK_HOME:-${HOME}/.grok}" ;;
    devin) echo "${config}/devin" ;;
    droid) echo "${HOME}/.factory" ;;
    kimi) echo "${KIMI_CODE_HOME:-${HOME}/.kimi-code}" ;;
    kilo) echo "${HOME}/.config/kilo" ;;
    qodercli) echo "${QODER_CONFIG_DIR:-${HOME}/.qoder}" ;;
    qwen) echo "${QWEN_HOME:-${HOME}/.qwen}" ;;
    letta) echo "${HOME}/.letta" ;;
    mastracode) echo "${HOME}/.mastracode" ;;
    antigravity-cli) echo "${ANTIGRAVITY_CLI_CONFIG_DIR:-${HOME}/.gemini/config}" ;;
  esac
}

# agent_skill_path prints where a program reads the skill. OpenCode reads the
# Claude Code folder if Claude Code is on this machine.
agent_skill_path() {
  case "$1" in
    claude) echo "${HOME}/.claude/skills/herdr/SKILL.md" ;;
    codex) echo "${HOME}/.codex/skills/herdr/SKILL.md" ;;
    pi) echo "${HOME}/.pi/agent/skills/herdr/SKILL.md" ;;
    opencode) have claude || echo "${HOME}/.config/opencode/skills/herdr/SKILL.md" ;;
    hermes) echo "${HOME}/.hermes/skills/autonomous-ai-agents/herdr/SKILL.md" ;;
  esac
}

agents_ready() {
  have herdr || return 1
  local agent status skill path
  status="$(herdr integration status 2>/dev/null)"
  skill="$(mktemp)"
  herdr --skill >"$skill"
  for agent in $AGENTS; do
    agent_found "$agent" || continue
    [ -d "$(agent_folder "$agent")" ] || continue
    if ! grep -Eq "^${agent}( \(experimental\))?: current" <<<"$status"; then
      rm -f "$skill"
      return 1
    fi
    path="$(agent_skill_path "$agent")"
    if [ -n "$path" ] && ! cmp -s "$skill" "$path"; then
      rm -f "$skill"
      return 1
    fi
  done
  rm -f "$skill"
}

# install_agents adds an integration and the skill for each agent program on
# this machine. It does not install the agent programs.
install_agents() {
  local agent skill path
  skill="$(mktemp)"
  herdr --skill >"$skill"
  for agent in $AGENTS; do
    agent_found "$agent" || continue
    if [ ! -d "$(agent_folder "$agent")" ]; then
      warn "Start ${agent} one time, and then run this script again."
      continue
    fi
    herdr integration install "$agent" >/dev/null 2>&1 || warn "The integration for ${agent} failed."
    path="$(agent_skill_path "$agent")"
    [ -z "$path" ] || install_file "$skill" "$path"
    ok "$agent"
  done
  rm -f "$skill"
}

# running_sessions prints the name of each Herdr session with a running server.
running_sessions() {
  herdr session list --json 2>/dev/null | python3 -I -c '
import json, sys
try:
    data = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
for session in data.get("sessions", []):
    if session.get("running"):
        print(session["name"])
' 2>/dev/null || true
}

# update_running_sessions changes nothing in the panes of a running session.
# A changed config.toml reaches each running server with reload-config, which
# keeps the panes. A server that runs an older Herdr than the one installed
# keeps running, and a note says how to restart it.
update_running_sessions() {
  [ "$MODE" != "check" ] && have herdr || return 0
  local name out installed version old=""
  installed="$(herdr --version 2>/dev/null | awk '{print $2}')"
  local changed=0
  [ "$(file_sha "${HOME}/.config/herdr/config.toml" 2>/dev/null || true)" = "$HERDR_CONFIG_BEFORE" ] || changed=1
  while IFS= read -r name; do
    [ -n "$name" ] || continue
    if [ "$changed" -eq 1 ]; then
      out="$(herdr --session "$name" server reload-config 2>&1)" || true
      case "$out" in
        *'"diagnostics":[]'*) ok "Session ${name}: the new Herdr configuration is active" ;;
        *) warn "Session ${name}: Herdr did not apply all of the new configuration. Run: herdr --session ${name} server reload-config" ;;
      esac
    fi
    version="$(herdr --session "$name" status server 2>/dev/null | awk '$1 == "version:" {print $2}')"
    [ -z "$version" ] || [ -z "$installed" ] || [ "$version" = "$installed" ] || old="${old} ${name}"
  done < <(running_sessions)
  [ -n "$old" ] || return 0
  info "These sessions still run an older Herdr than ${installed}:${old}. Their programs keep running, and Herdr ${installed} attaches to them."
  info "To use Herdr ${installed} in a session, run: herdr session stop <name>, and open the session again. A stop ends the programs in its panes. The layout comes back."
}

# optional_tools_ready succeeds if each tool that herdspace add installed has
# its pinned version.
optional_tools_ready() {
  local name
  for name in $(tools_mine); do
    tool_known "$name" || continue
    tool_current "$name" || return 1
  done
}

# setup_optional_tools copies the pins for herdspace add, keeps the added tools
# current, and offers the missing tools once for each version. See lib/herdspace/tools.sh.
setup_optional_tools() {
  if [ "$MODE" != "check" ]; then
    mkdir -p "$STATE_DIR"
    cp "${REPO_ROOT}/tools/versions.tsv" "${STATE_DIR}/versions.tsv"
  fi
  run_part "Optional tools" optional_tools_ready tools_keep_current
  [ "$MODE" = "check" ] || tools_offer "${HS_RELEASE:-}"
  # A tool that the person agreed to, and that could not be installed, shows as failed.
  local failed
  for failed in $TOOLS_FAILED; do
    SUMMARY="${SUMMARY}${failed}|failed|0
"
  done
}

setup_server_common() {
  run_part "Remove the old Neovim" neovim_retired retire_neovim
  note_neovim_kept
  run_part "Auto Title plugin" auto_title_ready install_auto_title
  run_part "Agent integrations and skill" agents_ready install_agents
  setup_optional_tools
  stop_setup_server
  update_running_sessions
}
