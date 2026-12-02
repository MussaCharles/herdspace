# shellcheck shell=bash
# The choices of a person in the Herdr configuration: the prefix key, the
# light or dark mode, a theme for each mode, and the accent color.
# "herdspace prefix", "herdspace mode", "herdspace theme", and
# "herdspace color" change them. Each choice has a file in ~/.config/herdspace/,
# and the setup writes the saved choices into the Herdr configuration, so that
# an update keeps them.
# bin/herdspace and bootstrap/lib/server.sh load this file. It defines
# functions and variables, and runs nothing.

HC_DIR="${HOME}/.config/herdspace"
# Herdr reads HERDR_CONFIG_PATH in place of the usual file, if it is set.
HC_CONFIG="${HERDR_CONFIG_PATH:-${HOME}/.config/herdr/config.toml}"
# Each choice: the name of its file in HC_DIR, its table, and its key. The
# mode and the themes change more than one key, so hc_look writes them.
HC_CHOICES="prefix keys prefix
accent theme.custom accent"

# The theme of each mode when the person chose none. Herdr pairs catppuccin
# with catppuccin-latte, and herdspace uses dracula for the dark mode.
THEME_DEFAULT="dracula"
THEME_LIGHT_DEFAULT="catppuccin-latte"
# The built-in light themes of Herdr 0.9.5. The other themes are dark.
# lib/hopen/look.py has the same list.
LIGHT_THEMES="catppuccin-latte tokyo-night-day gruvbox-light one-light solarized-light kanagawa-lotus rose-pine-dawn"
# The row color of the dark mode, as active_row_bg in config/herdr/config.toml.
# The light mode uses the row color of its theme.
HC_DARK_ROW="#45475a"

# hc_is_light THEME succeeds if THEME is a light theme.
hc_is_light() {
  case " $LIGHT_THEMES " in *" $1 "*) return 0 ;; esac
  return 1
}

# hc_get FILE TABLE KEY prints the string value of KEY in TABLE, or nothing.
hc_get() {
  awk -v table="[$2]" -v key="$3" '
    /^\[/ { inside = ($0 == table); next }
    inside && $0 ~ "^" key "[ \t]*=" {
      sub("^" key "[ \t]*=[ \t]*\"", ""); sub(/".*$/, ""); print; exit
    }
  ' "$1" 2>/dev/null
}

# hc_set SRC TABLE KEY VALUE OUT [bare] writes SRC to OUT, with VALUE for KEY
# in TABLE. A missing line goes at the end of the table, before its empty
# lines, and a missing table at the end of the file. An empty VALUE removes the
# line. With "bare", VALUE has no quotes, as true and false.
hc_set() {
  awk -v table="[$2]" -v key="$3" -v value="$4" -v bare="${6:-}" '
    function put() { if (value != "") print key " = " (bare ? value : "\"" value "\""); done = 1 }
    function blanks() { for (; held > 0; held--) print "" }
    inside && !done && /^[ \t]*$/ { held++; next }
    /^\[/ {
      if (inside && !done) put()
      blanks()
      inside = ($0 == table); print
      if (inside && !seen) { seen = 1 }
      next
    }
    { blanks() }
    inside && !done && $0 ~ "^" key "[ \t]*=" { put(); next }
    { print }
    END {
      if (inside && !done) put()
      blanks()
      if (!seen && value != "") { print ""; print table; put() }
    }
  ' "$1" >"$5"
}

# hc_text_ok VALUE succeeds if VALUE can stand in a TOML string with no
# escape: no quote, no backslash, and no space.
hc_text_ok() {
  case "$1" in
    "" | *'"'* | *\\* | *[[:space:]]*) return 1 ;;
  esac
}

# hc_saved NAME prints the saved choice NAME, or nothing.
hc_saved() {
  local value
  value="$(head -n 1 "${HC_DIR}/$1" 2>/dev/null | tr -d '[:space:]')"
  hc_text_ok "$value" && printf '%s\n' "$value"
}

# hc_render SRC OUT writes SRC to OUT with each saved choice. It fails if no
# choice is saved, or if each saved choice matches SRC already.
hc_render() {
  local src="$1" out="$2" name table key value changed=1 tmp
  cp "$src" "$out" || return 1
  while read -r name table key; do
    value="$(hc_saved "$name")" || continue
    [ "$value" != "$(hc_get "$out" "$table" "$key")" ] || continue
    tmp="$(mktemp)" || return 1
    hc_set "$out" "$table" "$key" "$value" "$tmp"
    cat "$tmp" >"$out"
    rm -f "$tmp"
    changed=0
  done <<EOF
$HC_CHOICES
EOF
  tmp="$(mktemp)" || return 1
  hc_look "$out" "$tmp"
  if ! cmp -s "$out" "$tmp"; then
    cat "$tmp" >"$out"
    changed=0
  fi
  rm -f "$tmp"
  return "$changed"
}

# hc_look_values prints the mode and the theme of each mode, as
# "MODE DARK LIGHT", from the saved choices. An older herdspace saved a light
# theme in the file "theme": that theme is the light theme, and the mode is
# light, unless the person chose a mode.
hc_look_values() {
  local mode dark="$THEME_DEFAULT" light="$THEME_LIGHT_DEFAULT" saved
  mode="$(hc_saved mode || true)"
  if saved="$(hc_saved theme)"; then
    if hc_is_light "$saved"; then
      light="$saved"
      mode="${mode:-light}"
    else
      dark="$saved"
    fi
  fi
  if saved="$(hc_saved theme-light)"; then light="$saved"; fi
  case "$mode" in auto | light | dark) ;; *) mode=dark ;; esac
  printf '%s %s %s\n' "$mode" "$dark" "$light"
}

# hc_look SRC OUT writes SRC to OUT with the mode and the themes:
# - dark: the dark theme, and the dark row color of [theme.custom].
# - light: the light theme, and the row color of the theme.
# - auto: Herdr follows the light or dark mode of the terminal of the client
#   (auto_switch), with dark_name and light_name. The dark row color moves to
#   [theme.custom.dark], which Herdr uses only in the dark mode.
hc_look() {
  local src="$1" out="$2" mode dark light row name auto dn="" ln="" row_all="" row_dark="" a b
  read -r mode dark light <<EOF
$(hc_look_values)
EOF
  row="$(hc_get "$src" theme.custom active_row_bg)"
  [ -n "$row" ] || row="$(hc_get "$src" theme.custom.dark active_row_bg)"
  [ -n "$row" ] || row="$HC_DARK_ROW"
  case "$mode" in
    light) name="$light" auto=false ;;
    auto) name="$dark" auto=true dn="$dark" ln="$light" row_dark="$row" ;;
    *) name="$dark" auto=false row_all="$row" ;;
  esac
  a="$(mktemp)" && b="$(mktemp)" || return 1
  cp "$src" "$a"
  hc_set "$a" theme name "$name" "$b" && cat "$b" >"$a"
  hc_set "$a" theme auto_switch "$auto" "$b" bare && cat "$b" >"$a"
  hc_set "$a" theme dark_name "$dn" "$b" && cat "$b" >"$a"
  hc_set "$a" theme light_name "$ln" "$b" && cat "$b" >"$a"
  hc_set "$a" theme.custom active_row_bg "$row_all" "$b" && cat "$b" >"$a"
  hc_set "$a" theme.custom.dark active_row_bg "$row_dark" "$b" && cat "$b" >"$a"
  # Leave out an empty [theme.custom.dark] table, and the empty line above it.
  awk '
    { line[n++] = $0 }
    END {
      for (i = 0; i < n; i++) {
        if (line[i] == "[theme.custom.dark]") {
          j = i + 1
          while (j < n && line[j] ~ /^[ \t]*$/) j++
          if (j == n || line[j] ~ /^\[/) {
            if (kept > 0 && out[kept - 1] ~ /^[ \t]*$/) kept--
            i = j - 1
            continue
          }
        }
        out[kept++] = line[i]
      }
      for (i = 0; i < kept; i++) print out[i]
    }
  ' "$a" >"$b" && cat "$b" >"$a"
  cat "$a" >"$out"
  rm -f "$a" "$b"
}

# hc_saved_list prints the saved choices, as "prefix Ctrl+A, mode auto,
# theme nord, accent #ec4899". The order stays the one of older releases:
# prefix, theme, accent.
hc_saved_list() {
  local name value out=""
  for name in prefix mode theme theme-light accent; do
    value="$(hc_saved "$name")" || continue
    [ "$name" != prefix ] || value="$(prefix_label "$value")"
    out="${out:+${out}, }${name} ${value}"
  done
  printf '%s\n' "$out"
}

# hc_check FILE prints the problems that Herdr finds in FILE, and fails if
# there is one. With no herdr, it succeeds.
hc_check() {
  command -v herdr >/dev/null 2>&1 || return 0
  local out
  out="$(HERDR_CONFIG_PATH="$1" herdr config check 2>&1)" || true
  case "$out" in
    'config: ok'*) return 0 ;;
  esac
  printf '%s\n' "$out" | sed -n '2,$p'
  return 1
}

# hc_manifest_update FILE OLD_SHA NEW_SHA records NEW_SHA for FILE in the
# manifest of the setup, if the manifest has OLD_SHA for it. Then the next
# update sees a file that no person changed, and replaces it with no question.
hc_manifest_update() {
  local manifest="${HOME}/.local/share/herdspace/manifest.tsv" tmp
  [ -f "$manifest" ] || return 0
  awk -F '\t' -v d="$1" -v s="$2" '$1 == d && $2 == s {found = 1} END {exit !found}' "$manifest" || return 0
  tmp="$(mktemp)" || return 0
  awk -F '\t' -v d="$1" '$1 != d' "$manifest" >"$tmp"
  printf '%s\t%s\n' "$1" "$3" >>"$tmp"
  cat "$tmp" >"$manifest"
  rm -f "$tmp"
}

# hc_reload applies the configuration to each running Herdr server. The
# panes stay.
hc_reload() {
  command -v herdr >/dev/null 2>&1 || return 0
  local name any=0
  while IFS= read -r name; do
    [ -n "$name" ] || continue
    any=1
    if herdr --session "$name" server reload-config >/dev/null 2>&1; then
      printf '  Session %s uses it now.\n' "$name"
    else
      printf '  Session %s did not reload. Run: herdr --session %s server reload-config\n' "$name" "$name"
    fi
  done < <(herdr session list --json 2>/dev/null | python3 -I -c '
import json, sys
try:
    data = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
for session in data.get("sessions", []):
    if session.get("running"):
        print(session["name"])
' 2>/dev/null)
  [ "$any" -eq 1 ] || printf '  Herdr uses it the next time it starts.\n'
}

# hc_write NEW NOUN VALUE checks the configuration NEW with Herdr, and writes
# it to HC_CONFIG, with the manifest. It fails if Herdr does not accept it.
hc_write() {
  local new="$1" noun="$2" value="$3" old sum
  if ! hc_check "$new" >"${new}.err"; then
    printf "herdspace: Herdr does not accept '%s' as the %s:\n" "$value" "$noun" >&2
    sed 's/^/  /' "${new}.err" >&2
    rm -f "$new" "${new}.err"
    return 1
  fi
  old="$(sha_of "$HC_CONFIG")"
  cat "$new" >"$HC_CONFIG" || { rm -f "$new" "${new}.err"; die "Could not write ${HC_CONFIG}."; }
  rm -f "$new" "${new}.err"
  sum="$(sha_of "$HC_CONFIG")"
  hc_manifest_update "$HC_CONFIG" "$old" "$sum"
}

# hc_save NAME VALUE DEFAULT saves the choice NAME. A VALUE equal to DEFAULT
# removes the saved file, so that a later release can change the default.
hc_save() {
  if [ "$2" = "$3" ]; then
    rm -f "${HC_DIR}/$1"
  elif ! { mkdir -p "$HC_DIR" && printf '%s\n' "$2" >"${HC_DIR}/$1"; }; then
    die "Could not write ${HC_DIR}/$1."
  fi
}

# hc_done NOUN LABEL says what changed, and reloads the running sessions.
hc_done() {
  if [ -f "$HC_CONFIG" ]; then
    printf '  The %s: %s. An update keeps it.\n' "$1" "$2"
    hc_reload
  else
    printf '  The %s: %s. This machine has no Herdr configuration yet. The setup of a server uses it.\n' "$1" "$2"
  fi
}

# hc_change NAME VALUE DEFAULT LABEL saves the choice NAME and writes it into
# the Herdr configuration. LABEL is the value for people.
hc_change() {
  local name="$1" value="$2" default="$3" label="$4" table key tmp noun="$1"
  [ "$name" != accent ] || noun="accent color"
  read -r table key <<EOF
$(printf '%s\n' "$HC_CHOICES" | awk -v n="$name" '$1 == n {print $2, $3}')
EOF
  if [ -f "$HC_CONFIG" ]; then
    tmp="$(mktemp)" || die "Could not make a temporary file."
    hc_set "$HC_CONFIG" "$table" "$key" "$value" "$tmp"
    hc_write "$tmp" "$noun" "$value" || exit 2
  fi
  hc_save "$name" "$value" "$default"
  hc_done "$noun" "$label"
}

# hc_change_look NOUN VALUE LABEL NAME:VALUE:DEFAULT... saves each choice NAME
# (mode, theme, or theme-light), and writes the mode and the themes into the
# Herdr configuration. If Herdr does not accept the result, the saved choices
# go back, and it exits 2.
hc_change_look() {
  local noun="$1" value="$2" label="$3" item name rest want default old tmp
  shift 3
  # An older herdspace saved a light theme in the file theme. Move it to
  # theme-light, and keep its light mode, so that the new choice starts from
  # the same look.
  if old="$(hc_saved theme)" && hc_is_light "$old"; then
    hc_saved theme-light >/dev/null || hc_save theme-light "$old" "$THEME_LIGHT_DEFAULT"
    hc_saved mode >/dev/null || hc_save mode light dark
    rm -f "${HC_DIR}/theme"
  fi
  old=""
  for item in "$@"; do
    name="${item%%:*}"
    old="${old}${name}:$(hc_saved "$name" || true) "
  done
  for item in "$@"; do
    name="${item%%:*}" rest="${item#*:}"
    want="${rest%%:*}" default="${rest#*:}"
    hc_save "$name" "$want" "$default"
  done
  if [ -f "$HC_CONFIG" ]; then
    tmp="$(mktemp)" || die "Could not make a temporary file."
    hc_look "$HC_CONFIG" "$tmp"
    if ! hc_write "$tmp" "$noun" "$value"; then
      for item in $old; do
        hc_save "${item%%:*}" "${item#*:}" ""
      done
      exit 2
    fi
  fi
  hc_done "$noun" "$label"
}
