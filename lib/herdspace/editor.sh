# shellcheck shell=bash
# herdspace editor, the editor that herdspace opens for editing.
# bin/herdspace loads this file. It defines functions and variables, and runs nothing.

# The viewer of hopen reads files. To change a file, herdspace opens an editor:
# HOPEN_EDITOR (for herdspace only), then the editor that "herdspace editor
# COMMAND" saved in ~/.config/herdspace/editor-command, then $VISUAL, then
# $EDITOR, then nano, or vi when there is no nano. lib/hopen/editor.py reads
# the same order. The choice never changes $EDITOR of the shell.

# editor_now prints the editor in use, a tab, and where it comes from.
editor_now() {
  local saved
  saved="$(head -n 1 "${HOME}/.config/herdspace/editor-command" 2>/dev/null || true)"
  if [ -n "${HOPEN_EDITOR:-}" ]; then
    printf '%s\tHOPEN_EDITOR' "$HOPEN_EDITOR"
  elif [ -n "$saved" ]; then
    printf '%s\therdspace editor' "$saved"
  elif [ -n "${VISUAL:-}" ]; then
    printf '%s\tVISUAL' "$VISUAL"
  elif [ -n "${EDITOR:-}" ]; then
    printf '%s\tEDITOR' "$EDITOR"
  elif command -v nano >/dev/null 2>&1; then
    printf 'nano\tdefault'
  else
    printf 'vi\tdefault'
  fi
}

# cmd_editor [COMMAND...|default] shows or chooses the editor of herdspace.
# reader and normal were the modes of the herdspace Neovim of older releases.
cmd_editor() {
  local file="${HOME}/.config/herdspace/editor-command" now why
  case "${1:-}" in
    "")
      now="$(editor_now)"
      why="${now#*$'\t'}"
      printf '  The editor of herdspace: %s (from %s).\n' "${now%%$'\t'*}" "$why"
      printf '  Ctrl+E, the edit actions, and hopen --edit open it. The viewer only reads.\n'
      printf '  To choose another one for herdspace only, run: herdspace editor COMMAND\n'
      printf '  To use $VISUAL, $EDITOR, or nano again, run: herdspace editor default\n'
      return 0
      ;;
    default)
      rm -f "$file"
      printf '  herdspace uses $VISUAL, then $EDITOR, then nano or vi again.\n'
      return 0
      ;;
    reader | normal)
      if [ -d "${HOME}/.config/herdspace-nvim" ]; then
        cmd_editor_mode "$1"
        return $?
      fi
      printf "herdspace: '%s' was a mode of the Neovim of older releases. This machine has none.\n" "$1" >&2
      exit 2
      ;;
  esac
  if ! command -v "${1%% *}" >/dev/null 2>&1; then
    printf "herdspace: '%s' is not a command on this machine. Nothing changed.\n" "$1" >&2
    exit 2
  fi
  if ! { mkdir -p "$(dirname "$file")" && printf '%s\n' "$*" >"$file"; }; then
    die "Could not write ${file}."
  fi
  printf '  The editor of herdspace: %s. $EDITOR of your shell does not change.\n' "$*"
}

# cmd_editor_mode reader|normal sets the defaults of the herdspace Neovim of an
# older release. Neovim reads the choice in ~/.config/herdspace/editor when it
# starts.
cmd_editor_mode() {
  local want="$1" file="${HOME}/.config/herdspace/editor" now
  now="$(cat "$file" 2>/dev/null || echo reader)"
  [ "$now" = normal ] || now=reader
  if [ "$want" = "$now" ]; then
    printf '  The Neovim mode is already %s. Nothing to change.\n' "$want"
    return 0
  fi
  if ! { mkdir -p "$(dirname "$file")" && printf '%s\n' "$want" >"$file"; }; then
    die "Could not write ${file}."
  fi
  printf '  The Neovim mode: %s. Neovim uses it the next time it starts.\n' "$want"
}
