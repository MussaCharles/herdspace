"""The shell completion of hopen, for zsh and bash.

Each script asks "hopen --complete lists|templates|tasks|themes" for the names, so
that they stay current.
"""
from . import core

ZSH = r'''#compdef hopen
_hopen() {
  local -a options
  options=(--all --list --templates --apply --convert --file --template --no-attach --trust --task --find --quick-open --quick-folder --grep --with-ignored --read --view --edit --ports --terminal --tree --tree-here --open --icons --breadcrumbs --auto-reveal --scroll-past --diff --syntax-style --background --theme --palette --completion --version --help)
  case "${words[CURRENT-1]}" in
    --template | --apply) compadd -- ${(f)"$(hopen --complete templates 2>/dev/null)"}; return ;;
    --convert) compadd -- ${(f)"$(hopen --complete lists 2>/dev/null)"}; return ;;
    --task) compadd -- ${(f)"$(hopen --complete tasks 2>/dev/null)"}; return ;;
    --file | --read | --view | --edit) _files; return ;;
    --completion) compadd zsh bash; return ;;
    --icons) compadd on off auto; return ;;
    --breadcrumbs|--auto-reveal) compadd on off; return ;;
    --scroll-past) compadd 0 1 3 5 10; return ;;
    --diff) compadd full colors strip; return ;;
    --syntax-style) compadd herdspace neovim lazygit; return ;;
    --background) compadd auto on off; return ;;
    --theme) compadd -- ${(f)"$(hopen --complete themes 2>/dev/null)"}; return ;;
  esac
  case "$PREFIX" in
    -*) compadd -- $options ;;
    */* | .*) _files -/ ;;
    *) compadd -- ${(f)"$(hopen --complete lists 2>/dev/null)"} ;;
  esac
}
compdef _hopen hopen
'''

BASH = r'''# This works with bash 3.2, the bash of macOS, which has no mapfile.
_hopen() {
  local cur="${COMP_WORDS[COMP_CWORD]}" prev="${COMP_WORDS[COMP_CWORD-1]}" words="" IFS=$'\n'
  case "$prev" in
    --template | --apply) words="$(hopen --complete templates 2>/dev/null)" ;;
    --convert) words="$(hopen --complete lists 2>/dev/null)" ;;
    --task) words="$(hopen --complete tasks 2>/dev/null)" ;;
    --completion) words=$'zsh\nbash' ;;
    --icons) words=$'on\noff\nauto' ;;
    --breadcrumbs|--auto-reveal) words=$'on\noff' ;;
    --scroll-past) words=$'0\n1\n3\n5\n10' ;;
    --diff) words=$'full\ncolors\nstrip' ;;
    --syntax-style) words=$'herdspace\nneovim\nlazygit' ;;
    --background) words=$'auto\non\noff' ;;
    --theme) words="$(hopen --complete themes 2>/dev/null)" ;;
    --file | --read | --view | --edit) COMPREPLY=($(compgen -f -- "$cur")); return ;;
    *)
      case "$cur" in
        -*) words=$'--all\n--list\n--templates\n--apply\n--convert\n--file\n--template\n--no-attach\n--trust\n--task\n--find\n--quick-open\n--quick-folder\n--grep\n--read\n--view\n--edit\n--ports\n--terminal\n--tree\n--tree-here\n--open\n--icons\n--breadcrumbs\n--auto-reveal\n--scroll-past\n--diff\n--syntax-style\n--background\n--theme\n--palette\n--completion\n--version\n--help' ;;
        */* | .*) COMPREPLY=($(compgen -d -- "$cur")); return ;;
        *) words="$(hopen --complete lists 2>/dev/null)" ;;
      esac
      ;;
  esac
  COMPREPLY=($(compgen -W "$words" -- "$cur"))
}
complete -o filenames -F _hopen hopen
'''


def completion_script(shell):
    """Return the completion script for zsh or bash."""
    if shell == "zsh":
        return ZSH
    if shell == "bash":
        return BASH
    raise core.Fail("hopen --completion needs zsh or bash.")
