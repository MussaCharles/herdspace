# shellcheck shell=bash
# herdspace mode, herdspace theme, and herdspace color, the look of Herdr.
# bin/herdspace loads this file after herdrconf.sh, which has THEME_DEFAULT,
# THEME_LIGHT_DEFAULT, and LIGHT_THEMES. It defines functions and variables,
# and runs nothing.
# THEMES is the list of the built-in themes of Herdr 0.9.5. theme_list asks
# the installed Herdr first.
THEMES="catppuccin catppuccin-latte terminal tokyo-night tokyo-night-day dracula nord gruvbox gruvbox-light one-dark one-light solarized solarized-light kanagawa kanagawa-lotus rose-pine rose-pine-dawn vesper"
# COLORS is the list of accent colors, a name and a value on each line. The
# palette of hopen has the same list in lib/hopen/look.py.
COLORS="red #ef4444
orange #f97316
yellow #eab308
green #22c55e
teal #14b8a6
cyan #06b6d4
blue #3b82f6
purple #a855f7
pink #ec4899"

# theme_list prints the names of the built-in themes, one on each line. The
# installed Herdr names them in its error for an unknown theme.
theme_list() {
  local tmp out
  if command -v herdr >/dev/null 2>&1 && tmp="$(mktemp)"; then
    printf '[theme]\nname = "herdspace-no-theme"\n' >"$tmp"
    out="$(HERDR_CONFIG_PATH="$tmp" herdr config check 2>&1 | sed -n 's/.*valid themes: //p' | tr -d ',')"
    rm -f "$tmp"
    # shellcheck disable=SC2086 # One theme on each line.
    if [ -n "$out" ]; then printf '%s\n' $out; return 0; fi
  fi
  # shellcheck disable=SC2086 # One theme on each line.
  printf '%s\n' $THEMES
}

# pick_random NOW prints a random line of stdin that is not NOW.
pick_random() {
  awk -v now="$1" -v seed="$RANDOM" 'BEGIN {srand(seed)} $1 != now {line[n++] = $0} END {if (n) print line[int(rand() * n)]}'
}

# look_now prints "MODE DARK LIGHT": the saved choices, or on a machine with
# a Herdr configuration and no saved theme, the theme of that file.
look_now() {
  local mode dark light name
  read -r mode dark light <<EOF
$(hc_look_values)
EOF
  if [ -f "$HC_CONFIG" ] && ! hc_saved theme >/dev/null && ! hc_saved theme-light >/dev/null; then
    name="$(hc_get "$HC_CONFIG" theme name)"
    if [ -n "$name" ] && hc_is_light "$name"; then light="$name"; elif [ -n "$name" ]; then dark="$name"; fi
  fi
  printf '%s %s %s\n' "$mode" "$dark" "$light"
}

# cmd_theme [NAME|random|default] shows or changes the theme of Herdr. A
# light theme is the theme of the light mode, and a dark theme the theme of the
# dark mode. In the light or the dark mode, a theme of the other kind changes
# the mode too, so that the new theme shows at once.
cmd_theme() {
  local want="${1:-}" mode dark light now slot kind default mode_item=""
  read -r mode dark light <<EOF
$(look_now)
EOF
  if [ "$mode" = light ]; then now="$light"; else now="$dark"; fi
  if [ -z "$want" ]; then
    printf '  The mode: %s. The theme of the dark mode: %s. The theme of the light mode: %s.\n' "$mode" "$dark" "$light"
    printf '  The themes: %s\n' "$(theme_list | tr '\n' ' ')"
    printf '  The light themes: %s\n' "$LIGHT_THEMES"
    printf '  To change a theme, run: herdspace theme NAME, or: herdspace theme random\n'
    printf '  To go back to %s and %s, run: herdspace theme default\n' "$THEME_DEFAULT" "$THEME_LIGHT_DEFAULT"
    printf '  To follow the light or dark mode of your computer, run: herdspace mode auto\n'
    return 0
  fi
  want="$(printf '%s' "$want" | tr '[:upper:]' '[:lower:]')"
  case "$want" in
    default)
      if [ "$dark" = "$THEME_DEFAULT" ] && [ "$light" = "$THEME_LIGHT_DEFAULT" ]; then
        printf '  The themes are %s and %s already. Nothing to change.\n' "$dark" "$light"
        return 0
      fi
      hc_change_look theme default "${THEME_DEFAULT} for the dark mode, ${THEME_LIGHT_DEFAULT} for the light mode" \
        "theme:${THEME_DEFAULT}:${THEME_DEFAULT}" "theme-light:${THEME_LIGHT_DEFAULT}:${THEME_LIGHT_DEFAULT}"
      return 0
      ;;
    random)
      # A theme of the same kind, so that the mode stays.
      if [ "$mode" = light ]; then
        want="$(theme_list | while read -r t; do hc_is_light "$t" && echo "$t"; done | pick_random "$now")"
      else
        want="$(theme_list | while read -r t; do hc_is_light "$t" || echo "$t"; done | pick_random "$now")"
      fi
      ;;
  esac
  if ! theme_list | grep -qx -- "$want"; then
    printf "herdspace: '%s' is not a theme of Herdr. Run 'herdspace theme' for the list.\n" "$1" >&2
    exit 2
  fi
  if hc_is_light "$want"; then
    slot="theme-light" kind=light default="$THEME_LIGHT_DEFAULT"
    [ "$mode" != dark ] || mode_item="mode:light:dark"
    [ "$want" != "$light" ] || [ -n "$mode_item" ] || { printf '  The theme of the light mode is %s already. Nothing to change.\n' "$want"; return 0; }
  else
    slot="theme" kind=dark default="$THEME_DEFAULT"
    [ "$mode" != light ] || mode_item="mode:dark:dark"
    [ "$want" != "$dark" ] || [ -n "$mode_item" ] || { printf '  The theme of the dark mode is %s already. Nothing to change.\n' "$want"; return 0; }
  fi
  # shellcheck disable=SC2086 # An empty mode_item adds no word.
  hc_change_look theme "$want" "$want, for the ${kind} mode" "${slot}:${want}:${default}" $mode_item
}

# cmd_mode [auto|light|dark|default] shows or changes the light or dark mode
# of Herdr. auto follows the terminal of the client: Herdr changes the theme
# when the computer changes its mode.
cmd_mode() {
  local want="${1:-}" mode dark light
  read -r mode dark light <<EOF
$(look_now)
EOF
  if [ -z "$want" ]; then
    printf '  The mode: %s. The theme of the dark mode: %s. The theme of the light mode: %s.\n' "$mode" "$dark" "$light"
    printf '  The modes: auto (follow the light or dark mode of your computer), light, and dark.\n'
    printf '  To change it, run: herdspace mode auto, herdspace mode light, or: herdspace mode dark\n'
    return 0
  fi
  want="$(printf '%s' "$want" | tr '[:upper:]' '[:lower:]')"
  [ "$want" != default ] || want=dark
  case "$want" in
    auto | light | dark) ;;
    *)
      printf "herdspace: '%s' is not a mode. Use auto, light, or dark.\n" "$1" >&2
      exit 2
      ;;
  esac
  if [ "$want" = "$mode" ]; then
    printf '  The mode is %s already. Nothing to change.\n' "$mode"
    return 0
  fi
  case "$want" in
    auto) hc_change_look mode auto "auto, with ${dark} in the dark and ${light} in the light" "mode:auto:dark" ;;
    light) hc_change_look mode light "light, with ${light}" "mode:light:dark" ;;
    dark) hc_change_look mode dark "dark, with ${dark}" "mode:dark:dark" ;;
  esac
}

# color_label VALUE prints the name of a color of the list, with its value,
# or the value alone. An empty value is the color of the theme.
color_label() {
  [ -n "$1" ] || { printf 'the color of the theme\n'; return 0; }
  printf '%s\n' "$COLORS" | awk -v v="$1" '$2 == v {print $1 " (" v ")"; found = 1} END {if (!found) print v}'
}

# cmd_color [NAME|#rrggbb|random|default] shows or changes the accent color
# of Herdr: the color of the headers and the highlights.
cmd_color() {
  local want="${1:-}" now value
  if [ -f "$HC_CONFIG" ]; then now="$(hc_get "$HC_CONFIG" theme.custom accent)"; else now="$(hc_saved accent || true)"; fi
  if [ -z "$want" ]; then
    printf '  The accent color of Herdr: %s.\n' "$(color_label "$now")"
    printf '  The colors: %s\n' "$(printf '%s\n' "$COLORS" | awk '{print $1}' | tr '\n' ' ')"
    printf '  To change it, run: herdspace color NAME, herdspace color "#rrggbb", or: herdspace color random\n'
    printf '  To use the color of the theme again, run: herdspace color default\n'
    return 0
  fi
  value="$(printf '%s' "$want" | tr '[:upper:]' '[:lower:]')"
  case "$value" in
    default) value="" ;;
    random) value="$(printf '%s\n' "$COLORS" | awk '{print $2, $1}' | pick_random "$now" | awk '{print $1}')" ;;
    \#[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]) ;;
    *)
      value="$(printf '%s\n' "$COLORS" | awk -v n="$value" '$1 == n {print $2}')"
      if [ -z "$value" ]; then
        printf "herdspace: '%s' is not a color. Use a name of 'herdspace color', or a value such as #ec4899.\n" "$want" >&2
        exit 2
      fi
      ;;
  esac
  if [ "$value" = "$now" ]; then
    printf '  The accent color is %s already. Nothing to change.\n' "$(color_label "$now")"
    return 0
  fi
  hc_change accent "$value" "" "$(color_label "$value")"
}
