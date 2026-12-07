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
  move_old_nvim
  # Neovim owns lazy-lock.json after the first start. :Lazy update changes it.
  SEED_ONLY="lazy-lock.json" install_tree "${REPO_ROOT}/config/nvim" "$NVIM_DIR"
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

# The herdspace editor is Neovim with NVIM_APPNAME=herdspace-nvim: its files are
# in ~/.config/herdspace-nvim, and its plugins in ~/.local/share/herdspace-nvim.
# ~/.config/nvim stays the folder of the person.
export HS_NVIM_APPNAME="herdspace-nvim"
NVIM_DIR="${HOME}/.config/${HS_NVIM_APPNAME}"
NVIM_DATA="${HOME}/.local/share/${HS_NVIM_APPNAME}"
OLD_NVIM_DIR="${HOME}/.config/nvim"

# hs_nvim runs the herdspace editor.
hs_nvim() { NVIM_APPNAME="$HS_NVIM_APPNAME" nvim "$@"; }

# old_nvim_is_herdspace succeeds if ~/.config/nvim holds only files that an
# older herdspace wrote and no person changed, the files that Neovim writes
# itself, and the backups of the setup.
old_nvim_is_herdspace() {
  local file src sha status
  [ -d "$OLD_NVIM_DIR" ] && [ ! -L "$OLD_NVIM_DIR" ] || return 1
  while IFS= read -r file <&3; do
    case "$file" in lazy-lock.json | lazyvim.json | *.bak-*) continue ;; esac
    src="${REPO_ROOT}/config/nvim/${file}"
    [ -f "${OLD_NVIM_DIR}/${file}" ] && [ ! -L "${OLD_NVIM_DIR}/${file}" ] || return 1
    if [ -f "$src" ]; then
      status="$(file_status "$src" "${OLD_NVIM_DIR}/${file}")"
      case "$status" in current | outdated) ;; *) return 1 ;; esac
    else
      # A file that herdspace no longer ships, from an older version.
      sha="$(file_sha "${OLD_NVIM_DIR}/${file}")"
      known_old "$src" "$sha" || return 1
    fi
  done 3< <(cd "$OLD_NVIM_DIR" && find . \( -type f -o -type l \) | sed 's|^\./||')
}

# OWN_NVIM_ANSWER keeps the answer "keep" about your own ~/.config/nvim, so
# that the next update does not ask again.
OWN_NVIM_ANSWER="${STATE_DIR}/own-nvim"

# own_nvim_note says that your own Neovim stays, and how to start the
# herdspace editor. Once in each run, so that an update with no change in your
# editor does not surprise you.
own_nvim_note() {
  info "Your own $(short_home "$OLD_NVIM_DIR") stays, and nvim starts it. For the herdspace editor, run: NVIM_APPNAME=${HS_NVIM_APPNAME} nvim. See https://github.com/MussaCharles/herdspace/blob/main/docs/setup.md#your-neovim-files"
  [ ! -f "$OWN_NVIM_ANSWER" ] || info "The setup does not ask again about it. To be asked in the next update, run: rm $(short_home "$OWN_NVIM_ANSWER")"
}

# show_nvim_diff shows the difference between your own ~/.config/nvim and the
# Neovim files of herdspace, in the pager.
show_nvim_diff() {
  local src="${REPO_ROOT}/config/nvim"
  printf '\n  The difference between %s (your files, -) and the herdspace editor (+).\n' "$(short_home "$OLD_NVIM_DIR")"
  if have git; then
    printf '  It opens in a pager. Press q to come back to the question.\n'
    sleep 1
    git --no-pager diff --no-index --color=always -- "$OLD_NVIM_DIR" "$src" | ${PAGER:-less -R} || true
  else
    diff -ru "$OLD_NVIM_DIR" "$src" | ${PAGER:-cat} || true
  fi
}

# decide_own_nvim sets DECISION to keep or replace for your own
# ~/.config/nvim. --keep-existing, "keep all", a saved answer, and a run with
# no terminal keep it. --replace-all and "replace all" use the herdspace
# editor. Else the setup asks, and saves a keep answer.
decide_own_nvim() {
  local answer
  case "$MODE" in
    keep) DECISION="keep"; return 0 ;;
    replace) DECISION="replace"; return 0 ;;
  esac
  if [ "$ASK_ALL" = "keep" ] || [ "$ASK_ALL" = "replace" ]; then
    DECISION="$ASK_ALL"
    return 0
  fi
  # --yes gives the answer of Enter: keep your own Neovim. It saves no
  # answer, so that a run at a terminal can still ask.
  if [ "${ASSUME_YES:-0}" = "1" ] && [ ! -f "$OWN_NVIM_ANSWER" ]; then
    DECISION="keep"
    yes_note "Kept your own $(short_home "$OLD_NVIM_DIR"). The herdspace editor starts with: NVIM_APPNAME=herdspace-nvim nvim"
    return 0
  fi
  if [ -f "$OWN_NVIM_ANSWER" ] || [ ! -t 0 ]; then
    DECISION="keep"
    return 0
  fi
  while true; do
    printf '\n  %s%sYou have your own %s, and nvim starts it.%s\n' "$C_BOLD" "$C_CYAN" "$(short_home "$OLD_NVIM_DIR")" "$C_RESET"
    printf '  The herdspace editor has its own folder, %s.\n\n' "$(short_home "$NVIM_DIR")"
    ui_key k "Keep your own Neovim. The setup does not ask again" "(Enter)"
    ui_key r "Use the herdspace editor (your folder goes to a backup)"
    ui_key d "Show the difference" "(q comes back)"
    printf '\n  Your choice: '
    IFS= read -r answer || answer="k"
    case "$answer" in
      r | replace) DECISION="replace"; return 0 ;;
      d | diff) show_nvim_diff ;;
      k | keep | "")
        DECISION="keep"
        mkdir -p "$(dirname "$OWN_NVIM_ANSWER")"
        echo keep >"$OWN_NVIM_ANSWER"
        return 0
        ;;
    esac
  done
}

# backup_old_nvim moves ~/.config/nvim to a backup folder.
backup_old_nvim() {
  local backup="${OLD_NVIM_DIR}.bak-${STAMP}"
  mv "$OLD_NVIM_DIR" "$backup"
  before_note_backup "$OLD_NVIM_DIR" "$backup"
  BACKUP_LIST="${BACKUP_LIST}${OLD_NVIM_DIR}
"
  CHANGED=$((CHANGED + 1))
  NVIM_BACKUP="$backup"
}

# move_old_nvim moves the Neovim files of an older herdspace out of
# ~/.config/nvim, to a backup folder. For a folder with files of the person,
# decide_own_nvim decides.
move_old_nvim() {
  if ! old_nvim_is_herdspace; then
    [ -e "$OLD_NVIM_DIR" ] && [ "${NVIM_APPNAME:-}" != "$HS_NVIM_APPNAME" ] || return 0
    if [ "$MODE" = "check" ]; then
      own_nvim_note
      return 0
    fi
    decide_own_nvim
    if [ "$DECISION" = "replace" ]; then
      backup_old_nvim
      info "Your own $(short_home "$OLD_NVIM_DIR") is now in $(short_home "$NVIM_BACKUP"). In a new shell, nvim starts the herdspace editor."
    else
      own_nvim_note
    fi
    return 0
  fi
  if [ "$MODE" = "check" ]; then
    note_todo "${OLD_NVIM_DIR} holds the Neovim files of an older herdspace"
    return 0
  fi
  backup_old_nvim
  info "The herdspace Neovim files are now in $(short_home "$NVIM_DIR"). The old $(short_home "$OLD_NVIM_DIR") is in $(short_home "$NVIM_BACKUP")."
  info "The old plugins in $(short_home "${HOME}/.local/share/nvim") stay. You can remove them."
}

# done_ready and done_mark use small files to record finished long steps.
done_ready() { [ -f "${STATE_DIR}/done/$1" ] && [ "$(cat "${STATE_DIR}/done/$1")" = "$2" ]; }

done_mark() {
  mkdir -p "${STATE_DIR}/done"
  printf '%s' "$2" >"${STATE_DIR}/done/$1"
}

nvim_lock_sha() { file_sha "${REPO_ROOT}/config/nvim/lazy-lock.json"; }

# nvim_lazy_loads succeeds when lazy.nvim, the plugin manager, loads. A
# folder alone is not enough: a stopped download can leave a part of it. The
# check starts Neovim with only lazy.nvim, so it downloads nothing.
nvim_lazy_loads() {
  local lazy="${NVIM_DATA}/lazy/lazy.nvim"
  [ -f "${lazy}/lua/lazy/core/config.lua" ] || return 1
  hs_limit 60 nvim --headless --clean --cmd "set rtp^=${lazy}" \
    "+lua vim.cmd(pcall(require, 'lazy.core.config') and 'qa!' or 'cq!')" </dev/null >/dev/null 2>&1
}

nvim_plugins_ready() {
  have nvim && [ -d "${NVIM_DATA}/lazy/LazyVim" ] && done_ready herdspace-nvim-plugins "$(nvim_lock_sha)" && nvim_lazy_loads
}

# HS_NVIM_PLUGIN_RETRY is the command that downloads the plugins again by hand.
HS_NVIM_PLUGIN_RETRY="NVIM_APPNAME=${HS_NVIM_APPNAME} nvim --headless \"+Lazy! restore\" +qa"

# install_nvim_plugins restores the plugins of lazy-lock.json. Lazy can exit 0
# when a download fails, so the step looks for LazyVim and checks that
# lazy.nvim loads, and tries one more time. Each try stops after
# HS_NVIM_PLUGIN_LIMIT seconds (600), so a download that hangs cannot stop
# the setup. When the plugins are still missing, the step warns, writes no
# done mark, and the summary says "failed". The next run tries again.
# nvim_plugin_total and nvim_plugin_count give the progress of the plugin step:
# the plugins in lazy-lock.json, and the plugin folders that exist.
nvim_plugin_total() { grep -c '": {' "${NVIM_DIR}/lazy-lock.json" 2>/dev/null || echo 0; }
nvim_plugin_count() { find "${NVIM_DATA}/lazy" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l | tr -d ' '; }

install_nvim_plugins() {
  local _try ready=0
  for _try in 1 2; do
    hs_limit "${HS_NVIM_PLUGIN_LIMIT:-600}" env NVIM_APPNAME="$HS_NVIM_APPNAME" nvim --headless "+Lazy! restore" +qa </dev/null >/dev/null 2>&1 &
    ui_wait $! "Neovim plugins" "$(nvim_plugin_total)" nvim_plugin_count || true
    if [ -d "${NVIM_DATA}/lazy/LazyVim" ] && nvim_lazy_loads; then ready=1; break; fi
  done
  if [ "$ready" -eq 0 ]; then
    warn "Neovim could not download its plugins. Check the network, and run the setup again, or run: ${HS_NVIM_PLUGIN_RETRY}"
    # shellcheck disable=SC2034 # run_part in bootstrap/lib/run.sh reads it.
    PART_RESULT=failed
    return 0
  fi
  done_mark herdspace-nvim-plugins "$(nvim_lock_sha)"
}

nvim_tools_ready() {
  [ "${SKIP_NVIM_TOOLS:-0}" = "1" ] && return 0
  have nvim && done_ready herdspace-nvim-tools "$(nvim_lock_sha)"
}

# The language servers that tools/nvim-wait.lua installs, and the progress of the step.
NVIM_SERVERS="vtsls json-lsp lua-language-server marksman pyright ruff taplo"
nvim_tool_count() {
  local name n=0
  for name in $NVIM_SERVERS; do
    [ ! -d "${NVIM_DATA}/mason/packages/${name}" ] || n=$((n + 1))
  done
  echo "$n"
}

install_nvim_tools() {
  info "This can take some minutes."
  # The first start installs the parser compiler. The second start builds the
  # parsers, and Neovim builds them only after it opens a file.
  local _pass total
  total="$(echo $NVIM_SERVERS | wc -w | tr -d ' ')"
  for _pass in 1 2; do
    hs_nvim --headless "${REPO_ROOT}/README.md" "+luafile ${REPO_ROOT}/tools/nvim-wait.lua" >/dev/null 2>&1 &
    ui_wait $! "Neovim language tools" "$total" nvim_tool_count || warn "Neovim did not finish all its language tools."
  done
  done_mark herdspace-nvim-tools "$(nvim_lock_sha)"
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

stop_setup_server() {
  [ "$STARTED_SERVER" = "1" ] || return 0
  herdr server stop >/dev/null 2>&1 || true
  local _try
  for _try in $(seq 1 40); do
    server_answers || break
    sleep 0.25
  done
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
  run_part "Neovim plugins" nvim_plugins_ready install_nvim_plugins
  run_part "Neovim language tools" nvim_tools_ready install_nvim_tools
  run_part "Auto Title plugin" auto_title_ready install_auto_title
  run_part "Agent integrations and skill" agents_ready install_agents
  setup_optional_tools
  stop_setup_server
  update_running_sessions
}
