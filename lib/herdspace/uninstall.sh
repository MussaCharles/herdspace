# shellcheck shell=bash
# herdspace uninstall, which removes what the setup wrote.
# bin/herdspace loads this file. It defines functions and variables, and runs nothing.

# herdspace uninstall removes what the setup wrote, and nothing else. The
# manifest, ~/.local/share/herdspace/manifest.tsv, holds the hash of each file
# that the setup wrote. A file with that hash has no change of yours, so it goes.
# A file with another hash is yours now, so it stays. The marked blocks go from
# the shell and Ghostty files, and your own lines stay.

# These lines are in a new ~/.zshrc and a new Ghostty file, outside the blocks.
# A file with only these lines and blanks holds nothing of yours.
TEMPLATE_LINES='# Your zsh configuration. herdspace changes only the marked block, and it
# never replaces this file.
# Put your own lines below. They load after herdspace, so they can change
# what it sets.
# Ghostty configuration. herdspace changes only its marked blocks, and it
# never replaces this file. Ghostty uses the last value of each setting, so
# a line of yours below the blocks wins.
# Put your own lines below.'
# The files with marked blocks, and the names of the blocks. The block "herdspace
# bash env" is not in the list: it holds your exports, so it always stays.
BLOCK_FILES=".zshrc .zprofile .config/ghostty/config.ghostty"
BLOCK_NAMES="herdspace|herdspace extras|herdspace keys|herdspace ssh|herdspace appearance"
# Folders that other programs share. The uninstall never removes them.
SHARED_DIRS=".config .local .local/bin .local/lib .local/share .cache Library Library/LaunchAgents Library/Application_Support .config/systemd .config/systemd/user"
UN_CHECK=1
UN_KEPT=""
UN_GONE=""
UN_DIRS=""
UN_SELF_KEEP=0
# UN_SELF_LIBS holds the modules of this command. They go last, with the command.
UN_SELF_LIBS=""
# 1 with --remove-packages, or when the person says yes to the question.
UN_PACKAGES=0
UN_YES=0
# 1 when the login shell went back to the one from before the setup.
UN_SHELL_DONE=0
UN_UNIT="${HOME}/.config/systemd/user/herdr.service"
UN_PLIST="${HOME}/Library/LaunchAgents/local.herdr.server.plist"

# un_home PATH prints PATH with ~ for the home folder.
un_home() { case "$1" in "$HOME"/*) printf '~%s' "${1#"$HOME"}" ;; *) printf '%s' "$1" ;; esac; }

# un_say VERB TEXT prints one line of the plan, or of the result. In a check,
# the verb is the plain form ("remove"), and in an uninstall it is the past ("removed").
un_say() {
  local verb="$1"
  [ "$UN_CHECK" -eq 1 ] || case "$verb" in
    remove) verb="removed" ;;
    edit) verb="edited" ;;
    restore) verb="restored" ;;
    disable) verb="disabled" ;;
  esac
  printf '  %-9s %s\n' "$verb" "$2"
}

# un_manifest_hash FILE prints the hash that the setup recorded for FILE.
un_manifest_hash() { awk -F '\t' -v d="$1" '$1 == d {print $2}' "${STATE}/manifest.tsv" 2>/dev/null | tail -n 1; }

# un_unchanged FILE succeeds if FILE is a plain file with the recorded hash.
un_unchanged() {
  local recorded
  [ -f "$1" ] && [ ! -L "$1" ] || return 1
  recorded="$(un_manifest_hash "$1")"
  [ -n "$recorded" ] && [ "$recorded" = "$(sha_of "$1")" ]
}

un_is_gone() { printf '%s' "$UN_GONE" | grep -Fxq -- "$1"; }

# un_drop FILE LABEL removes FILE, or in a check, says that it would.
un_drop() {
  UN_GONE="${UN_GONE}$1
"
  UN_DIRS="${UN_DIRS}$(dirname "$1")
"
  [ "$UN_CHECK" -eq 1 ] || rm -f "$1"
  un_say remove "$(un_home "$1")${2:+ ($2)}"
}

# un_without FILE NAME... prints FILE with each marked block removed. A blank
# line that follows a block at the top of the file goes with it.
un_without() {
  local file="$1" name tmp
  shift
  tmp="$(mktemp)"
  cat "$file" >"$tmp"
  for name in "$@"; do
    awk -v begin="# >>> ${name} >>>" -v end="# <<< ${name} <<<" '
      $0 == begin { skip = 1; top = (NR == 1); next }
      skip && $0 == end { skip = 0; drop = top; top = 0; next }
      skip { next }
      drop && $0 ~ /^[ \t]*$/ { drop = 0; next }
      { drop = 0; print }' "$tmp" >"${tmp}.next"
    cat "${tmp}.next" >"$tmp"
    rm -f "${tmp}.next"
  done
  cat "$tmp"
  rm -f "$tmp"
}

# un_only_template FILE succeeds if FILE has no line besides blanks and the
# lines of the templates.
un_only_template() {
  local left
  left="$(grep -v '^[[:space:]]*$' "$1" | grep -vxF -f <(printf '%s\n' "$TEMPLATE_LINES") || true)"
  [ -z "$left" ]
}

# un_service_off stops the login service from starting again. It never stops a
# running server, because a stop closes every pane.
un_service_off() {
  if un_unchanged "$UN_UNIT"; then
    if [ "$UN_CHECK" -eq 1 ]; then
      un_say disable "the Herdr login service (a running server keeps running)"
    else
      if command -v systemctl >/dev/null 2>&1; then systemctl --user disable herdr.service >/dev/null 2>&1 || true; fi
      un_say disable "the Herdr login service (a running server keeps running)"
    fi
  fi
  if un_unchanged "$UN_PLIST"; then
    printf '  %-9s %s\n' note "The LaunchAgent stops loading at your next login. A running server keeps running."
  fi
}

# un_files removes each file of the manifest that no person changed.
un_files() {
  local file self="${HOME}/.local/bin/herdspace"
  if [ ! -f "${STATE}/manifest.tsv" ]; then
    printf '  There is no manifest of installed files, so no file is removed.\n'
    return 0
  fi
  while IFS=$'\t' read -r file _; do
    case "$file" in "$HOME"/*) ;; *) continue ;; esac
    { [ -e "$file" ] || [ -L "$file" ]; } || continue
    if un_unchanged "$file"; then
      # This command and its modules go last, because the uninstall runs from them.
      case "$file" in
        "$self") ;;
        "${HOME}/.local/lib/herdspace/"*) UN_SELF_LIBS="${UN_SELF_LIBS}${file}
" ;;
        *) un_drop "$file" ;;
      esac
    else
      UN_KEPT="${UN_KEPT}${file}
"
      [ "$file" != "$self" ] || UN_SELF_KEEP=1
      printf '  %-9s %s (you changed it)\n' keep "$(un_home "$file")"
    fi
  done < <(awk -F '\t' 'NF >= 2 {last[$1] = $2} END {for (f in last) print f "\t" last[f]}' "${STATE}/manifest.tsv" | sort)
}

# un_blocks removes the marked blocks from the files of a person.
un_blocks() {
  local f file name had tmp ifs="$IFS"
  for f in $BLOCK_FILES; do
    file="${HOME}/${f}"
    { [ -f "$file" ] && [ ! -L "$file" ]; } || continue
    ! un_is_gone "$file" || continue
    had=""
    IFS='|'
    for name in $BLOCK_NAMES; do
      if grep -qxF -- "# >>> ${name} >>>" "$file"; then had="${had}${had:+|}${name}"; fi
    done
    [ -n "$had" ] || { IFS="$ifs"; continue; }
    # shellcheck disable=SC2086 # One word for each block name.
    set -- $had
    IFS="$ifs"
    tmp="$(mktemp)"
    un_without "$file" "$@" >"$tmp"
    if [ ! -s "$tmp" ] || un_only_template "$tmp"; then
      un_drop "$file" "it has only the blocks of herdspace"
    else
      [ "$UN_CHECK" -eq 1 ] || cat "$tmp" >"$file"
      un_say edit "$(un_home "$file"): the herdspace blocks go, your lines stay"
    fi
    rm -f "$tmp"
  done
  if [ -f "${HOME}/.zshenv" ] && grep -qxF '# >>> herdspace bash env >>>' "${HOME}/.zshenv"; then
    printf '  %-9s %s\n' keep "$(un_home "${HOME}/.zshenv"): the block with the exports that the setup moved from your bash files"
  fi
}

# un_mission_control gives the Ctrl arrow shortcuts back to Mission Control, if
# the setup turned them off. The file done/mission-control records that.
un_mission_control() {
  local mark="${STATE}/done/mission-control" pair
  local activate="${ACTIVATE_SETTINGS:-/System/Library/PrivateFrameworks/SystemAdministration.framework/Resources/activateSettings}"
  [ -f "$mark" ] || return 0
  if [ "$UN_CHECK" -eq 0 ]; then
    for pair in "32 126" "33 125" "79 123" "81 124"; do
      # shellcheck disable=SC2086 # One word for the shortcut and one for the key.
      set -- $pair
      defaults write com.apple.symbolichotkeys AppleSymbolicHotKeys -dict-add "$1" \
        "<dict><key>enabled</key><true/><key>value</key><dict><key>type</key><string>standard</string><key>parameters</key><array><integer>65535</integer><integer>$2</integer><integer>8650752</integer></array></dict></dict>"
    done
    [ ! -x "$activate" ] || "$activate" -u >/dev/null 2>&1 || true
    rm -f "$mark"
  fi
  un_say restore "the Ctrl arrow shortcuts of Mission Control (log out and in if a key does not work)"
}

# un_generated removes what herdspace makes by itself: the plugins and the data
# of its Neovim, and two files that Neovim writes. The folder with the Neovim
# files stays if it holds a file of yours.
un_generated() {
  local nvim="${HOME}/.config/herdspace-nvim" d f other=0
  if [ -d "$nvim" ]; then
    while IFS= read -r f; do
      case "$f" in */lazy-lock.json | */lazyvim.json) continue ;; esac
      un_is_gone "$f" || other=1
    done < <(find "$nvim" -type f -o -type l 2>/dev/null)
    if [ "$other" -eq 0 ]; then
      for f in "$nvim/lazy-lock.json" "$nvim/lazyvim.json"; do
        [ ! -f "$f" ] || un_drop "$f"
      done
    fi
  fi
  for d in "${HOME}/.local/share/herdspace-nvim" "${HOME}/.local/state/herdspace-nvim" "${XDG_CACHE_HOME:-$HOME/.cache}/herdspace-nvim"; do
    [ -d "$d" ] || continue
    [ "$UN_CHECK" -eq 1 ] || rm -rf "$d"
    un_say remove "$(un_home "$d")/ (the data of the herdspace Neovim)"
  done
}

# un_prune removes each empty folder that held a removed file, up to your home
# folder and the folders that other programs share.
un_prune() {
  local dir stop
  [ "$UN_CHECK" -eq 0 ] || return 0
  while IFS= read -r dir; do
    [ -n "$dir" ] || continue
    while [ "$dir" != "$HOME" ] && [ "$dir" != "/" ] && [ -d "$dir" ]; do
      for stop in $SHARED_DIRS; do
        [ "$dir" != "${HOME}/${stop//_/ }" ] || break 2
      done
      rmdir "$dir" 2>/dev/null || break
      dir="$(dirname "$dir")"
    done
  done <<<"$UN_DIRS"
}

# un_state removes the choices, the cache, the state, and then this command.
un_state() {
  local conf="${HOME}/.config/herdspace" self="${HOME}/.local/bin/herdspace" file
  if [ -d "$conf" ]; then
    if [ "$UN_CHECK" -eq 0 ]; then
      rm -f "$conf/keys" "$conf/look" "$conf/editor" "$conf/prefix" "$conf/mode" "$conf/theme" "$conf/theme-light" "$conf/accent"
      if rmdir "$conf" 2>/dev/null; then
        un_say remove "$(un_home "$conf")/"
      else
        printf '  %-9s %s\n' keep "$(un_home "$conf")/ (it holds a backup or a file of yours)"
      fi
    else
      un_say remove "$(un_home "$conf")/ (your choice of keys, look, editor, prefix, mode, themes, and color, and the folder if it is empty)"
    fi
  fi
  if [ -d "$CACHE" ]; then
    [ "$UN_CHECK" -eq 1 ] || rm -rf "$CACHE"
    un_say remove "$(un_home "$CACHE")/"
  fi
  if [ -d "$STATE" ]; then
    [ "$UN_CHECK" -eq 1 ] || rm -rf "$STATE"
    un_say remove "$(un_home "$STATE")/ (the manifest, the saved setup, and the downloaded releases)"
  fi
  if [ "$UN_SELF_KEEP" -eq 0 ]; then
    printf '%s' "$UN_SELF_LIBS" | while IFS= read -r file; do [ -z "$file" ] || un_drop "$file"; done
    [ "$UN_CHECK" -eq 1 ] || rmdir "${HOME}/.local/lib/herdspace/mermaid-cli" "${HOME}/.local/lib/herdspace" 2>/dev/null || true
  fi
  if [ -e "$self" ] && [ "$UN_SELF_KEEP" -eq 0 ]; then
    [ "$UN_CHECK" -eq 1 ] || rm -f "$self"
    un_say remove "$(un_home "$self") (this command)"
  fi
}

# un_tree_sitter removes the tree-sitter that the setup installed to
# ~/.local/bin, on a system with an old glibc. The file installed/tree-sitter in
# the state folder holds its checksum. A file with another checksum is not the
# one that the setup wrote, so it stays. A tree-sitter that the system or a
# person installed has no such file, and stays.
un_tree_sitter() {
  local file="${HOME}/.local/bin/tree-sitter" mark="${STATE}/installed/tree-sitter"
  [ -f "$mark" ] || return 0
  { [ -e "$file" ] || [ -L "$file" ]; } || return 0
  if [ -f "$file" ] && [ "$(tools_sha "$file")" = "$(cat "$mark")" ]; then
    un_drop "$file" "the tree-sitter that the setup installed"
  else
    UN_KEPT="${UN_KEPT}${file}
"
    printf '  %-9s %s (you changed it)\n' keep "$(un_home "$file")"
  fi
}

# un_tools removes the optional tools that herdspace add installed.
un_tools() {
  local name
  for name in $(tools_mine); do
    tool_known "$name" || continue
    if [ "$UN_CHECK" -eq 0 ]; then
      tool_uninstall "$name" >/dev/null 2>&1 || printf '  [warn] Could not remove %s.\n' "$name"
    fi
    un_say remove "${name} (an optional tool of herdspace add)"
  done
}

# un_tmp_dirs prints the folders where a stopped setup can leave a temporary
# file: the folders of the manifest, and the folders of the setup, also below
# them, as hs_tmp_dirs in bootstrap/lib/before.sh. The list is a function and
# not a comment inside < <(...): bash 3.2, the bash of macOS, reads such a
# comment as commands, and the uninstall then found no temporary file.
un_tmp_dirs() {
  {
    printf '%s\n' "$HOME" "$STATE"
    [ ! -f "${STATE}/manifest.tsv" ] || awk -F '\t' '{ sub(/\/[^\/]*$/, "", $1); print $1 }' "${STATE}/manifest.tsv"
    find "${HOME}/.config" "${HOME}/.local/bin" "${HOME}/.local/lib/herdspace" "${HOME}/.local/lib/hopen" \
      "${HOME}/Library/LaunchAgents" "${HOME}/Library/Application Support/lazygit" -maxdepth 4 -type d 2>/dev/null
  } | sort -u
}

# un_partial handles a setup that stopped before its end: it says so, and
# removes the temporary files that such a setup leaves next to the files that
# it writes (.NAME.hs-tmp.PID). They are always files of herdspace.
un_partial() {
  local dir file
  [ -f "${STATE}/run-in-progress" ] || return 0
  printf '  The last setup, from %s, stopped before its end. The uninstall removes what it wrote.\n\n' "$(cat "${STATE}/run-in-progress")"
  while IFS= read -r dir; do
    [ -d "$dir" ] || continue
    while IFS= read -r file; do
      [ "$UN_CHECK" -eq 1 ] || rm -f "$file"
      un_say remove "$(un_home "$file") (a temporary file of the stopped setup)"
    done < <(find "$dir" -maxdepth 1 -type f \( -name '.*.hs-tmp.*' -o -name '.*.hs-new' \) 2>/dev/null)
  done < <(un_tmp_dirs)
  if [ -d "${HOME}/.local/opt/neovim.hs-new" ]; then
    [ "$UN_CHECK" -eq 1 ] || rm -rf "${HOME}/.local/opt/neovim.hs-new"
    un_say remove "$(un_home "${HOME}/.local/opt/neovim.hs-new") (a half download of the stopped setup)"
  fi
}

# un_before_dir prints the record of the state before the first setup, or
# fails for a setup from before that record.
un_before_dir() { [ -d "${STATE}/before" ] && printf '%s' "${STATE}/before"; }

# un_restore_files puts back each file or folder of the person that the setup
# replaced, from its backup, when the herdspace copy is gone: the uninstall
# removed it because no person changed it. When you changed the herdspace
# copy, both stay, and the line says how to put the old one back.
un_restore_files() {
  local before path backup
  before="$(un_before_dir)" || return 0
  [ -f "${before}/files.tsv" ] || return 0
  while IFS=$'\t' read -r path backup; do
    [ -n "$path" ] && { [ -e "$backup" ] || [ -L "$backup" ]; } || continue
    if un_is_gone "$path" || { [ ! -e "$path" ] && [ ! -L "$path" ]; }; then
      [ "$UN_CHECK" -eq 1 ] || mv "$backup" "$path"
      un_say restore "$(un_home "$path") (your version from before the setup)"
    else
      printf '  %-9s %s\n' keep "$(un_home "$path") (you changed it) and its backup from before the setup. To use the old one: mv $(un_home "$backup") $(un_home "$path")"
    fi
  done <"${before}/files.tsv"
}

# un_login_shell sets the login shell back to the one from before the setup.
# Without sudo or a terminal for the password, it says the command.
un_login_shell() {
  local before old now user
  before="$(un_before_dir)" || return 0
  # Only a login shell that the setup changed goes back. On a Mac, the setup
  # does not change it.
  [ -f "${before}/shell-set" ] || return 0
  old="$(cat "${before}/shell" 2>/dev/null)"
  [ -n "$old" ] || return 0
  if [ "$(uname -s)" = "Darwin" ]; then
    now="$(dscl . -read "/Users/$(id -un)" UserShell 2>/dev/null | awk '{print $2}')"
  else
    now="$(getent passwd "$(id -un)" 2>/dev/null | cut -d: -f7)"
  fi
  [ "$old" != "$now" ] || return 0
  # The setup sets zsh. A shell that you chose after the setup stays.
  case "$now" in */zsh) ;; *) return 0 ;; esac
  if [ ! -x "$old" ]; then
    printf '  %-9s %s\n' keep "the login shell ${now}: the one from before the setup, ${old}, is gone"
    return 0
  fi
  if [ "$UN_CHECK" -eq 1 ]; then
    un_say restore "the login shell: ${now} goes back to ${old}"
    return 0
  fi
  user="$(id -un)"
  if { [ "$(id -u)" -eq 0 ] && chsh -s "$old" "$user" >/dev/null 2>&1; } ||
    { command -v sudo >/dev/null 2>&1 && sudo -n chsh -s "$old" "$user" >/dev/null 2>&1; } ||
    { [ -t 0 ] && chsh -s "$old"; }; then
    UN_SHELL_DONE=1
    un_say restore "the login shell: ${old} (it starts in a new login)"
  else
    printf '  %-9s %s\n' keep "the login shell ${now}. To go back to ${old}, run: chsh -s ${old}"
  fi
}

# un_packages_now prints the installed packages, as packages_now in
# bootstrap/lib/before.sh does: one "KIND<TAB>NAME" line each.
un_packages_now() {
  if command -v brew >/dev/null 2>&1; then
    brew list --formula -1 2>/dev/null | sed 's/^/brew-formula\t/'
    brew list --cask -1 2>/dev/null | sed 's/^/brew-cask\t/'
  fi
  if command -v dpkg-query >/dev/null 2>&1; then
    dpkg-query -W -f '${Status}\t${Package}\n' 2>/dev/null | awk -F '\t' '$1 ~ /(install|hold) ok installed$/ {print "apt\t" $2}'
  fi
  return 0
}

# un_added_packages prints the packages that a setup added and that are still
# installed, one "KIND<TAB>NAME" line each.
un_added_packages() {
  local before
  before="$(un_before_dir)" || return 0
  [ -s "${before}/added" ] || return 0
  comm -12 <(sort -u "${before}/added") <(un_packages_now | sort -u)
}

# un_remove_apt NAME... removes apt packages only when apt removes no other
# package with them.
un_remove_apt() {
  local sudo="" plan extra
  [ "$(id -u)" -eq 0 ] || sudo="sudo"
  plan="$(apt-get remove -s "$@" 2>/dev/null | awk '/^Remv / {print $2}')"
  extra="$(comm -23 <(printf '%s\n' "$plan" | sort -u) <(printf '%s\n' "$@" | sort -u) | grep . || true)"
  if [ -n "$extra" ]; then
    printf '  %-9s %s\n' keep "the apt packages $*: apt would also remove $(printf '%s' "$extra" | tr '\n' ' ')"
    return 1
  fi
  if [ -z "$sudo" ] || sudo -n true 2>/dev/null || [ -t 0 ]; then
    $sudo env DEBIAN_FRONTEND=noninteractive apt-get remove -y -q "$@" >/dev/null 2>&1 && return 0
  fi
  printf '  %-9s %s\n' keep "the apt packages. Remove them with: sudo apt-get remove $*"
  return 1
}

# un_packages removes the packages that the setup added, which were not there
# before it, with --remove-packages or when the person says yes. A package of
# the person, from before the setup, never goes. Homebrew keeps a formula that
# another formula needs.
un_packages() {
  local list kind name formulas="" casks="" apts="" answer left
  list="$(un_added_packages)"
  [ -n "$list" ] || return 0
  while IFS=$'\t' read -r kind name; do
    case "$kind" in
      brew-formula) formulas="${formulas} ${name}" ;;
      brew-cask) casks="${casks} ${name}" ;;
      apt) apts="${apts} ${name}" ;;
    esac
  done <<<"$list"
  printf '\n  The setup installed these packages, which were not here before it:\n'
  [ -z "$formulas" ] || printf '    Homebrew:%s\n' "$formulas"
  [ -z "$casks" ] || printf '    Homebrew casks:%s\n' "$casks"
  [ -z "$apts" ] || printf '    apt:%s\n' "$apts"
  if [ "$UN_CHECK" -eq 1 ]; then
    printf '  They stay, unless you add --remove-packages or say yes when the uninstall asks.\n\n'
    return 0
  fi
  if [ "$UN_PACKAGES" -eq 0 ] && [ "$UN_YES" -eq 0 ] && [ -t 0 ]; then
    printf '  Remove them too? Other programs of yours can use them. [y/N] '
    IFS= read -r answer || answer=""
    case "$answer" in y | Y | yes) UN_PACKAGES=1 ;; esac
  fi
  if [ "$UN_PACKAGES" -eq 0 ]; then
    printf '  They stay. To remove them later, run: herdspace uninstall --remove-packages (before the uninstall), or remove each by hand.\n\n'
    return 0
  fi
  if [ -n "$casks" ]; then
    # shellcheck disable=SC2086 # One word for each cask.
    brew uninstall --cask $casks >/dev/null 2>&1 || printf '  [warn] Homebrew could not remove each cask:%s\n' "$casks"
  fi
  # A formula that another formula needs goes in a later pass, or stays.
  left="$formulas"
  for _ in 1 2 3 4 5; do
    [ -n "$left" ] || break
    formulas="$left"
    left=""
    for name in $formulas; do
      brew uninstall --formula "$name" >/dev/null 2>&1 || left="${left} ${name}"
    done
    [ "$left" != "$formulas" ] || break
  done
  [ -z "$left" ] || printf '  %-9s %s\n' keep "these Homebrew formulas, because other formulas need them:${left}"
  if [ -n "$apts" ]; then
    # shellcheck disable=SC2086 # One word for each package.
    un_remove_apt $apts || true
  fi
  un_say remove "the packages that the setup added$([ -z "$left" ] || printf ', except the ones above')"
  printf '\n'
}

# un_stays says what the uninstall leaves, and how to remove it by hand.
un_stays() {
  printf '\n  What stays:\n'
  printf '    Your projects, your Herdr sessions, and each file of yours. A running Herdr server keeps running.\n'
  printf '    Herdr, and the tools of the setup (zsh, Neovim, lazygit, eza, zoxide, fzf, bat, fd, delta).\n'
  if [ "$(uname -s)" = "Darwin" ]; then
    printf '      Remove a package by hand: brew uninstall <name>. For Ghostty: brew uninstall --cask ghostty\n'
  else
    printf '      Remove a package by hand: sudo apt-get remove <name>. For a tool in ~/.local/bin: rm ~/.local/bin/<name>\n'
    printf '      Remove the Neovim of the setup: rm -r ~/.local/opt/neovim. Turn off the linger of the login service: loginctl disable-linger\n'
  fi
  if [ "$UN_SHELL_DONE" -eq 0 ] && ! un_before_dir >/dev/null; then
    printf '    Your login shell. To go back to bash: chsh -s /bin/bash\n'
  fi
  printf '    Oh My Zsh and its plugins. Remove them by hand: rm -rf ~/.oh-my-zsh\n'
  printf '    The backups of the setup, named *.bak-<date>, besides the ones that went back in place. Delete them when you do not need them.\n'
  if ! un_before_dir >/dev/null; then
    printf '\n  This setup is older than herdspace 0.30.0, so it has no record of the machine before it.\n'
    printf '  The uninstall does not put back your old files, your login shell, or remove packages. Use the backups above.\n'
  fi
  printf '    The integrations and the plugin of Herdr. See: herdr integration --help and herdr plugin --help\n'
}

cmd_uninstall() {
  local a answer="" yes=0 file
  UN_CHECK=0
  for a in "$@"; do
    case "$a" in
      --check) UN_CHECK=1 ;;
      --yes | -y) yes=1; UN_YES=1 ;;
      --remove-packages) UN_PACKAGES=1 ;;
      *) printf "herdspace: 'uninstall' does not know '%s'. Use --check, --yes, or --remove-packages.\n" "$a" >&2; exit 2 ;;
    esac
  done
  [ -d "$STATE" ] || [ -e "${HOME}/.local/bin/herdspace" ] || die "herdspace is not set up here. ${STATE} does not exist."
  if [ "$UN_CHECK" -eq 1 ]; then
    printf '  This is a check. Nothing changes.\n\n'
  else
    printf '  This removes the files that the herdspace setup wrote, and each marked block.\n'
    printf '  A file that you changed stays. To see the list first, run: herdspace uninstall --check\n'
    if [ "$yes" -eq 0 ]; then
      [ -t 0 ] || die "There is no terminal to ask. Run: herdspace uninstall --yes"
      printf '\n  Uninstall herdspace? [y/N] '
      IFS= read -r answer || answer=""
      case "$answer" in y | Y | yes) ;; *) printf '  Nothing changed.\n'; return 0 ;; esac
    fi
    printf '\n'
  fi
  un_partial
  un_service_off
  un_files
  un_restore_files
  un_blocks
  un_mission_control
  un_generated
  un_tree_sitter
  un_prune
  un_tools
  un_login_shell
  un_packages
  [ "$UN_CHECK" -eq 1 ] || ! command -v systemctl >/dev/null 2>&1 || systemctl --user daemon-reload >/dev/null 2>&1 || true
  un_state
  un_stays
  if [ "$UN_CHECK" -eq 1 ]; then
    printf '\n  Nothing changed. To uninstall, run: herdspace uninstall\n'
  elif [ -n "$UN_KEPT" ]; then
    printf '\n  Done. These files stay, because you changed them:\n'
    printf '%s' "$UN_KEPT" | while IFS= read -r file; do [ -z "$file" ] || printf '    %s\n' "$(un_home "$file")"; done
  else
    printf '\n  Done. herdspace is removed.\n'
  fi
}
