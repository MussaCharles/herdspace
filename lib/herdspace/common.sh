# shellcheck shell=bash
# The helpers that more than one command of herdspace uses.
# bin/herdspace loads this file. It defines functions and variables, and runs nothing.

# hs_mode prints the mode of the Herdr configuration, as lib/hopen/mode.py
# reads it: auto with auto_switch, light with a light theme, else dark.
hs_mode() {
  awk '
    /^\[/ { inside = ($0 == "[theme]"); next }
    inside && /^auto_switch[ \t]*=[ \t]*true/ { auto = 1 }
    inside && /^name[ \t]*=/ { sub(/^name[ \t]*=[ \t]*"/, ""); sub(/".*$/, ""); name = $0 }
    END {
      if (auto) { print "auto"; exit }
      n = split("catppuccin-latte tokyo-night-day gruvbox-light one-light solarized-light kanagawa-lotus rose-pine-dawn", light, " ")
      for (i = 1; i <= n; i++) if (light[i] == name) { print "light"; exit }
      print "dark"
    }
  ' "${HERDR_CONFIG_PATH:-${HOME}/.config/herdr/config.toml}" 2>/dev/null || echo dark
}

# hs_paint KIND TEXT prints TEXT in the color of KIND, as the views of the
# palette do (lib/hopen/paint.py), with the colors of the mode: title, name,
# good, warn, bad, or dim. With NO_COLOR, or when the output is not a terminal,
# it prints TEXT only.
hs_paint() {
  local code
  if [ -n "${NO_COLOR:-}" ] || [ ! -t 1 ]; then
    printf '%s' "$2"
    return 0
  fi
  HS_MODE="${HS_MODE:-$(hs_mode)}"
  case "${HS_MODE}:$1" in
    light:title) code='1;38;2;130;48;238' ;;
    light:name) code='38;2;3;107;149' ;;
    light:good) code='38;2;46;114;31' ;;
    light:warn) code='38;2;140;89;18' ;;
    light:bad) code='38;2;200;14;54' ;;
    light:*) code='38;2;108;111;133' ;;
    auto:title) code='1;38;2;157;94;246' ;;
    auto:name) code='38;2;3;141;170' ;;
    auto:good) code='38;2;4;150;41' ;;
    auto:warn) code='38;2;124;134;6' ;;
    auto:bad) code='38;2;255;24;24' ;;
    auto:*) code='38;2;108;123;170' ;;
    *:title) code='1;38;2;189;147;249' ;;
    *:name) code='38;2;139;233;253' ;;
    *:good) code='38;2;80;250;123' ;;
    *:warn) code='38;2;241;250;140' ;;
    *:bad) code='38;2;255;85;85' ;;
    *) code='38;2;98;114;164' ;;
  esac
  printf '\033[%sm%s\033[0m' "$code" "$2"
}

die() { printf '  [err]  %s\n' "$*" >&2; exit 1; }

installed() { cat "${STATE}/version" 2>/dev/null || echo unknown; }

# latest_now asks GitHub for the tag of the latest release. The latest release
# is never a pre-release. It sends no data about this machine.
latest_now() {
  curl -fsSI --connect-timeout 3 --max-time 6 "https://github.com/${REPO}/releases/latest" 2>/dev/null |
    tr -d '\r' | awk 'tolower($1) == "location:" {print $2}' | tail -n 1 | sed -n 's|.*/releases/tag/\([0-9][^/]*\)$|\1|p'
}

# newer A B succeeds if version A is newer than version B.
newer() {
  case "$1$2" in *[!0-9.]*) return 1 ;; esac
  [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -t . -k 1,1n -k 2,2n -k 3,3n | tail -n 1)" = "$1" ]
}

sha_of() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f 1; else shasum -a 256 "$1" | cut -d ' ' -f 1; fi; }

# fresh FILE MINUTES succeeds if FILE changed in the last MINUTES.
fresh() { [ -n "$(find "$1" -mmin "-$2" 2>/dev/null)" ]; }
