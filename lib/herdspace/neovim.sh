# shellcheck shell=bash
# herdspace remove neovim, and the setup step that does the same on an update.
# bin/herdspace and bootstrap/lib/server.sh load this file after tools.sh. It
# defines functions and variables, and runs nothing.
#
# Older releases of herdspace installed Neovim, LazyVim, its plugins, the
# language tools of Mason, and the parsers of Tree-sitter. The viewer of
# hopen reads files now, and the editor of the person edits, so herdspace
# does not need them. This file removes only what herdspace installed:
#
#   - the configuration in ~/.config/herdspace-nvim, file by file, each one
#     checked against the checksum in the manifest. A file that the person
#     changed gets a backup first (FILE.bak-DATE) and then goes.
#   - the data of that configuration: the plugins, the Mason tools, the
#     parsers, and the caches. They are in folders named herdspace-nvim.
#   - the program, when the setup installed it: on Linux, ~/.local/opt/neovim
#     with the link ~/.local/bin/nvim, and on macOS, the Homebrew formula
#     that the "before" record lists as added by the setup.
#
# A Neovim that the person or the system installed stays, and so does the
# configuration of the person (~/.config/nvim): nothing here touches them.

NV_APPNAME="herdspace-nvim"

nv_config() { printf '%s/.config/%s' "$HOME" "$NV_APPNAME"; }
nv_manifest() { printf '%s/manifest.tsv' "$(tools_state)"; }

# nv_data_dirs prints the folders of the data of the herdspace Neovim.
nv_data_dirs() {
  printf '%s\n' "${HOME}/.local/share/${NV_APPNAME}" "${HOME}/.local/state/${NV_APPNAME}" "${XDG_CACHE_HOME:-$HOME/.cache}/${NV_APPNAME}"
}

# NV_FILES lists the configuration files that older releases wrote. They name
# the files of herdspace when the manifest has no line for them, for example
# on an install from before the manifest, or after the manifest was removed.
NV_FILES="init.lua lua/config/autocmds.lua lua/config/keymaps.lua lua/config/lazy.lua lua/config/options.lua lua/plugins/close.lua lua/plugins/explorer.lua lua/plugins/markdown.lua lua/plugins/python.lua lua/plugins/ui.lua lua/preview.lua"

# nv_manifest_files prints the configuration files that the setup wrote: the
# files that the manifest names, and the files of NV_FILES when a mark, the
# program, or the data of the herdspace Neovim shows that the setup was here.
nv_manifest_files() {
  local rel conf d seen=0
  conf="$(nv_config)"
  {
    [ ! -f "$(nv_manifest)" ] || awk -F '\t' -v p="${conf}/" 'index($1, p) == 1 {print $1}' "$(nv_manifest)"
    [ -z "$(nv_marks)" ] || seen=1
    [ -z "$(nv_program)" ] || seen=1
    for d in $(nv_data_dirs); do [ ! -d "$d" ] || seen=1; done
    if [ "$seen" = 1 ]; then
      for rel in $NV_FILES; do [ ! -e "${conf}/${rel}" ] && [ ! -L "${conf}/${rel}" ] || printf '%s/%s\n' "$conf" "$rel"; done
    fi
  } | sort -u
}

# nv_known_hash FILE succeeds when the hash of FILE is the hash of a version
# that a release of herdspace shipped (bootstrap/known-hashes.tsv).
nv_known_hash() {
  local list="${REPO_ROOT:-}/bootstrap/known-hashes.tsv" rel
  [ -n "${REPO_ROOT:-}" ] && [ -f "$list" ] || return 1
  rel="config/nvim/${1#"$(nv_config)"/}"
  grep -Fxq -- "${rel}"$'\t'"$(tools_sha "$1")" "$list"
}

nv_recorded() { awk -F '\t' -v d="$1" '$1 == d {h = $2} END {print h}' "$(nv_manifest)" 2>/dev/null; }

# nv_marks prints the marks that the plugin and tool steps of the setup wrote.
nv_marks() {
  local name
  for name in herdspace-nvim-plugins herdspace-nvim-tools; do
    [ ! -f "$(tools_state)/done/${name}" ] || printf '%s\n' "$(tools_state)/done/${name}"
  done
}

# nv_program prints "tree" when the setup unpacked Neovim to ~/.local/opt/neovim
# (Linux), "brew" when the setup installed the Homebrew formula (macOS), or nothing.
nv_program() {
  local state
  state="$(tools_state)"
  if [ -f "${state}/installed/neovim" ] && [ -d "${HOME}/.local/opt/neovim" ]; then
    echo tree
  elif [ "$(uname -s)" = "Darwin" ] && grep -qx "brew-formula$(printf '\t')neovim" "${state}/before/added" 2>/dev/null &&
    command -v brew >/dev/null 2>&1 && brew list --formula -1 2>/dev/null | grep -qx neovim; then
    echo brew
  fi
}

# nv_ours succeeds when herdspace set up the Neovim configuration: the
# manifest names its files, or a step of the setup left a mark.
nv_ours() {
  [ -n "$(nv_manifest_files)" ] || [ -n "$(nv_marks)" ]
}

# nv_pending succeeds when something of the herdspace Neovim is still here.
nv_pending() {
  local f d
  [ -z "$(nv_program)" ] || return 0
  [ -z "$(nv_marks)" ] || return 0
  while IFS= read -r f; do
    if [ -n "$f" ] && { [ -e "$f" ] || [ -L "$f" ]; }; then return 0; fi
  done < <(nv_manifest_files)
  if nv_ours; then
    for d in $(nv_data_dirs); do [ ! -d "$d" ] || return 0; done
    [ ! -f "$(nv_config)/lazy-lock.json" ] || return 0
    [ ! -f "$(nv_config)/lazyvim.json" ] || return 0
  fi
  return 1
}

nv_say() { printf '  %-9s %s\n' "$1" "$(nv_short "$2")"; }
nv_short() { case "$1" in "$HOME"/*) printf '~%s' "${1#"$HOME"}" ;; *) printf '%s' "$1" ;; esac; }

# neovim_plan prints what neovim_remove removes, and changes nothing.
neovim_plan() { NV_DRY=1 neovim_remove; }

# neovim_remove removes the herdspace Neovim, as the file says. It prints each
# step. It fails only when a step could not finish.
neovim_remove() {
  local dry="${NV_DRY:-0}" f d kind recorded stamp left=0 conf rc=0 nv_state mf mtmp
  stamp="${STAMP:-$(date +%Y%m%d-%H%M%S)}"
  conf="$(nv_config)"
  nv_state="$(tools_state)"
  mf="${nv_state}/manifest.tsv"
  mtmp="${nv_state}/.manifest.tsv.hs-tmp.$$"
  # The configuration files of the setup. A changed file gets a backup first.
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    [ -f "$f" ] || [ -L "$f" ] || continue
    recorded="$(nv_recorded "$f")"
    if [ -L "$f" ] || { [ -z "$recorded" ] && ! nv_known_hash "$f"; } || { [ -n "$recorded" ] && [ "$recorded" != "$(tools_sha "$f")" ]; }; then
      case "$(basename "$f")" in
        lazy-lock.json | lazyvim.json) [ "$dry" = 1 ] || rm -f "$f"; nv_say remove "$f"; continue ;;
      esac
      nv_say backup "${f}.bak-${stamp} (you changed this file, so it has a backup)"
      if [ "$dry" != 1 ]; then
        mv -f "$f" "${f}.bak-${stamp}"
        BACKUP_LIST="${BACKUP_LIST:-}${f}
"
      fi
    else
      [ "$dry" = 1 ] || rm -f "$f"
      nv_say remove "$f"
    fi
  done < <(nv_manifest_files)
  # Files that Neovim wrote itself.
  if nv_ours; then
    for f in "${conf}/lazy-lock.json" "${conf}/lazyvim.json"; do
      [ ! -f "$f" ] || { [ "$dry" = 1 ] || rm -f "$f"; nv_say remove "$f"; }
    done
    for d in $(nv_data_dirs); do
      [ -d "$d" ] || continue
      [ "$dry" = 1 ] || rm -rf "$d"
      nv_say remove "${d}/ (plugins, Mason tools, parsers, or caches of the herdspace Neovim)"
    done
  fi
  for f in $(nv_marks); do
    [ "$dry" = 1 ] || rm -f "$f"
  done
  # The program.
  kind="$(nv_program)"
  case "$kind" in
    tree)
      nv_say remove "${HOME}/.local/opt/neovim/ (the Neovim that the setup unpacked)"
      if [ "$dry" != 1 ]; then
        rm -rf "${HOME}/.local/opt/neovim" "${nv_state}/installed/neovim"
        if [ -L "${HOME}/.local/bin/nvim" ] && [ "$(readlink "${HOME}/.local/bin/nvim")" = "${HOME}/.local/opt/neovim/bin/nvim" ]; then
          rm -f "${HOME}/.local/bin/nvim"
        fi
        rmdir "${HOME}/.local/opt" 2>/dev/null || true
      fi
      nv_say remove "${HOME}/.local/bin/nvim (the link to it)"
      ;;
    brew)
      nv_say remove "the Homebrew formula neovim (the setup installed it)"
      if [ "$dry" != 1 ] && ! brew uninstall --formula neovim >/dev/null 2>&1; then
        printf '  [warn] Homebrew could not remove neovim. Another formula can need it. Run: brew uninstall neovim\n'
        rc=1
      fi
      ;;
  esac
  if [ "$dry" != 1 ]; then
    # Forget the files: the manifest no longer lists them.
    if [ -f "$mf" ] && [ -n "$(awk -F '\t' -v p="${conf}/" 'index($1, p) == 1 {print 1; exit}' "$mf")" ]; then
      awk -F '\t' -v p="${conf}/" 'index($1, p) != 1' "$mf" >"$mtmp" && mv -f "$mtmp" "$mf"
    fi
    # Empty folders of the configuration go. A file of the person keeps its folder.
    if [ -d "$conf" ]; then
      find "$conf" -depth -type d -empty -exec rmdir {} + 2>/dev/null || true
      if [ -d "$conf" ]; then
        left=1
        while IFS= read -r f; do
          case "$f" in *.bak-*) ;; *) nv_say keep "$f (not a file of the setup)" ;; esac
        done < <(find "$conf" -type f -o -type l 2>/dev/null)
      fi
    fi
    # shellcheck disable=SC2034 # The setup reads it.
    NV_LEFT="$left"
  fi
  return "$rc"
}

# neovim_stays says what stays: the Neovim and the configuration of the person.
neovim_stays() {
  local where
  where="$(command -v nvim 2>/dev/null || true)"
  [ -n "$where" ] && printf '  Your Neovim stays: %s\n' "$(nv_short "$where")"
  [ ! -e "${HOME}/.config/nvim" ] || printf '  Your configuration stays: ~/.config/nvim\n'
  return 0
}

# neovim_command is "herdspace remove neovim".
neovim_command() {
  if ! nv_pending; then
    printf '  herdspace has no Neovim of its own here. Nothing to remove.\n'
    neovim_stays
    return 0
  fi
  printf '  herdspace no longer needs Neovim. This removes what the setup installed:\n'
  neovim_remove || return 1
  printf '  Removed the Neovim of herdspace.\n'
  neovim_stays
  return 0
}
