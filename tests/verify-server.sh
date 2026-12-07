#!/usr/bin/env bash
# verify-server.sh checks a finished server setup. It runs after a bootstrap.
# Usage: tests/verify-server.sh <linux|macos>
set -uo pipefail
PLATFORM="${1:?linux or macos}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# hjson FIELD [OPTIONS] reads one field of the JSON of herdr on its input (tests/herdr_json.py).
hjson() { python3 -I "$ROOT/tests/herdr_json.py" "$@"; }
export PATH="${HOME}/.local/bin:${PATH}"
failures=0
pass() { printf 'PASS %s\n' "$1"; }
fail() { printf 'FAIL %s\n' "$1"; failures=$((failures + 1)); }
check() { local name="$1"; shift; if "$@" >/dev/null 2>&1; then pass "$name"; else fail "$name"; fi; }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1:0:300}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }
same() { check "$1" cmp -s "$2" "$3"; }

for tool in herdr nvim lazygit delta eza zoxide fzf rg bat fd hopen herdr-update-check herdspace; do
  check "command ${tool}" command -v "$tool"
done
check 'nvim runs' nvim --version
check 'delta runs' delta --version
check 'eza runs' eza --version

same 'herdr configuration' "$ROOT/config/herdr/config.toml" "$HOME/.config/herdr/config.toml"
if [ "$PLATFORM" = linux ]; then lg="$HOME/.config/lazygit"; else lg="$HOME/Library/Application Support/lazygit"; fi
same 'lazygit configuration' "$ROOT/config/lazygit/config.yml" "$lg/config.yml"
same 'neovim keys' "$ROOT/config/nvim/lua/config/keymaps.lua" "$HOME/.config/herdspace-nvim/lua/config/keymaps.lua"
[ ! -e "$HOME/.config/nvim" ] && pass 'the setup writes nothing in ~/.config/nvim' || fail 'the setup writes nothing in ~/.config/nvim'
# The herdspace editor runs with NVIM_APPNAME, as the herdspace shell sets it.
export NVIM_APPNAME=herdspace-nvim
same 'herdspace shell' "$ROOT/config/shell/zshrc.zsh" "$HOME/.config/herdspace/zshrc.zsh"
contains "$(cat "$HOME/.zshrc")" '# >>> herdspace >>>' 'zshrc loads the herdspace shell from a block'
same 'p10k' "$ROOT/config/shell/p10k.zsh" "$HOME/.p10k.zsh"
contains "$(cat "$HOME/.config/herdspace/env.zsh")" 'BOOTSTRAP_PROMPT_COLOR=30' 'server prompt color'
contains "$(cat "$HOME/.zprofile")" 'herdr-update-check' 'zprofile block'

# Shell behavior with and without a real terminal.
plain="$(zsh -i -c 'alias ls; whence z; print -r -- NO_TTY_OK' </dev/null 2>&1)"
contains "$plain" NO_TTY_OK 'zsh starts with no terminal'
lacks "$plain" 'eza' 'agents keep plain ls'
lacks "$plain" 'monitor' 'no gitstatus error'
tty_out="$(python3 "$ROOT/tests/pty_run.py" 25 '' zsh -i -c 'whence -w ls; whence -w z; whence -w p10k; print -r -- STARTUP_STATUS=$?; ls -la / >/dev/null && print -r -- LS_LA_OK; ls -ltrF / >/dev/null && print -r -- LS_LTRF_OK; print -r -- TTY_OK; exit' 2>&1)"
contains "$tty_out" TTY_OK 'zsh starts in a terminal'
contains "$tty_out" 'STARTUP_STATUS=0' 'zsh startup ends with status 0'
contains "$tty_out" 'ls: function' 'ls runs eza in a terminal'
contains "$tty_out" 'LS_LA_OK' 'ls -la works in a terminal'
contains "$tty_out" 'LS_LTRF_OK' 'ls -ltrF works in a terminal'
contains "$tty_out" 'z: function' 'zoxide in a terminal'
contains "$tty_out" 'p10k: function' 'powerlevel10k loaded'
lacks "$tty_out" 'command not found' 'no missing commands at start'
lacks "$tty_out" 'Insecure completion' 'no insecure directory warning'

# lazygit reads its configuration and quits.
work="$(mktemp -d)"
git -C "$work" init -q
git -C "$work" -c user.name=t -c user.email=t@example.com commit -q --allow-empty -m init
lg_out="$(cd "$work" && python3 "$ROOT/tests/pty_run.py" 8 'q' lazygit 2>&1)"
contains "$lg_out" 'Status' 'lazygit opens'
lacks "$lg_out" 'field' 'lazygit accepts its configuration'

# Neovim loads the configuration and the preview logic works.
# The body runs in pcall, and Neovim always quits: a headless Neovim with an
# error before its qa! waits forever, and once held a CI job until its limit.
cat >"$work/test.lua" <<'LUA'
local ok, err = pcall(function()
local preview = require("preview")
local a, b = vim.fn.tempname(), vim.fn.tempname()
vim.fn.writefile({ "a" }, a); vim.fn.writefile({ "b" }, b)
preview.open(a)
local first = preview.current()
preview.open(b)
local result = {
  ok = pcall(require, "neo-tree"),
  colors = vim.g.colors_name,
  replaced = not vim.api.nvim_buf_is_valid(first),
  current = preview.current() ~= nil,
}
preview.pin()
result.pinned = preview.current() == nil
result.confirm = vim.o.confirm
result.netrw_off = vim.g.loaded_netrw == 1
result.flush = vim.api.nvim_get_hl(0, { name = "Normal" }).bg == nil
result.venv = require("lazy.core.config").plugins["venv-selector.nvim"] ~= nil
local md = require("lazy.core.plugin").values(require("lazy.core.config").plugins["render-markdown.nvim"], "opts", false)
result.md_icons = #(md.heading and md.heading.icons or {})
result.md_checkbox = md.checkbox and md.checkbox.enabled == true
result.image_off = not (Snacks.config.image and Snacks.config.image.enabled)
result.ctrl_q = vim.fn.maparg("<C-q>", "n") ~= ""
vim.fn.writefile({ vim.json.encode(result) }, vim.env.RESULT)
end)
if not ok then vim.fn.writefile({ vim.json.encode({ error = tostring(err) }) }, vim.env.RESULT) end
vim.cmd("qa!")
LUA
# perl stops Neovim after 40 seconds with SIGALRM, also on macOS, which has no timeout command.
(cd "$work" && RESULT="$work/result.json" perl -e 'alarm shift; exec @ARGV or die' 40 nvim --headless "+luafile $work/test.lua" >"$work/test.out" 2>&1)
rc=$?
nv="$(cat "$work/result.json" 2>/dev/null)"
if [ "$rc" -eq 0 ] && [ -n "$nv" ]; then pass 'the Neovim check ends'; else fail "the Neovim check ends: exit ${rc}"; tail -n 20 "$work/test.out" | sed 's/^/  nvim: /'; fi
lacks "$nv" '"error"' 'the Neovim check runs with no error'
contains "$nv" '"colors":"onedark"' 'neovim theme'
contains "$nv" '"ok":true' 'neo-tree loads'
contains "$nv" '"replaced":true' 'preview replaces the old buffer'
contains "$nv" '"pinned":true' 'pin keeps the buffer'
contains "$nv" '"confirm":true' 'neovim asks before it quits with unsaved changes'
contains "$nv" '"netrw_off":true' 'netrw shows no folder listing in the editor'
contains "$nv" '"flush":true' 'the editor has the background of the terminal'
contains "$nv" '"venv":true' 'the Python venv selector is set up'
contains "$nv" '"md_icons":6' 'Markdown headings show icons'
contains "$nv" '"md_checkbox":true' 'Markdown checkboxes show as boxes'
contains "$nv" '"image_off":true' 'Neovim shows no images, because they make it slow'
contains "$nv" '"ctrl_q":true' 'Ctrl+Q is mapped at startup'

# `nvim .` opens the file tree and an empty editor, with no folder buffer.
cat >"$work/tree.lua" <<'LUA'
vim.defer_fn(function()
  local tree, folder = false, false
  local focused = vim.bo[vim.api.nvim_get_current_buf()].filetype == "neo-tree"
  for _, win in ipairs(vim.api.nvim_list_wins()) do
    local buf = vim.api.nvim_win_get_buf(win)
    if vim.bo[buf].filetype == "neo-tree" then tree = true end
    local name = vim.api.nvim_buf_get_name(buf)
    if name ~= "" and vim.fn.isdirectory(name) == 1 then folder = true end
  end
  vim.fn.writefile({ vim.json.encode({ tree = tree, folder = folder, focused = focused }) }, vim.env.RESULT)
  vim.cmd("qa!")
end, 3000)
LUA
# NVIM_LIMIT is the most seconds that a Neovim check can take. pty_run.py ends
# when Neovim quits, so a fast machine does not wait for it. A slow runner
# took more than 12 seconds to start Neovim and write the result.
NVIM_LIMIT=40
tree_out="$(cd "$work" && RESULT="$work/tree.json" python3 "$ROOT/tests/pty_run.py" "$NVIM_LIMIT" '' nvim . "+luafile $work/tree.lua" >/dev/null 2>&1; cat "$work/tree.json" 2>/dev/null)"
contains "$tree_out" '"tree":true' 'nvim . opens the file tree'
contains "$tree_out" '"folder":false' 'nvim . keeps no folder buffer in the editor'
contains "$tree_out" '"focused":true' 'nvim . puts the cursor in the file tree'

# A Markdown file opens with no warnings and no spell marks, because the
# files are for reading.
printf '# A\n#### B\nteh  \n' >"$work/read.md"
cat >"$work/read.lua" <<'LUA'
vim.defer_fn(function()
  vim.fn.writefile({ vim.json.encode({
    diag = vim.diagnostic.is_enabled(),
    spell = vim.wo.spell,
    ft = vim.bo.filetype,
  }) }, vim.env.RESULT)
  vim.cmd("qa!")
end, 3000)
LUA
read_out="$(cd "$work" && RESULT="$work/read.json" python3 "$ROOT/tests/pty_run.py" "$NVIM_LIMIT" '' nvim read.md "+luafile $work/read.lua" >"$work/read.screen" 2>&1; cat "$work/read.json" 2>/dev/null)"
# With no result, show the last screen of Neovim, so that a CI log says what
# stopped it, for example a question.
[ -n "$read_out" ] || { echo "  screen: the Neovim screen of the Markdown check:"; grep -v '^[[:space:]]*$' "$work/read.screen" | tail -n 15 | sed 's/^/  screen: /'; }
contains "$read_out" '"ft":"markdown"' 'a Markdown file opens as Markdown'
contains "$read_out" '"diag":false' 'the editor shows no warnings'
contains "$read_out" '"spell":false' 'a Markdown file has no spell marks'
# herdspace editor normal keeps the defaults of LazyVim: the warnings are on,
# and herdspace adds no rule against the spell marks. A Lua file has no spell
# check, so no question about a spell file can stop Neovim.
mkdir -p "$HOME/.config/herdspace" && echo normal >"$HOME/.config/herdspace/editor"
printf 'local x = 1\n' >"$work/normal.lua"
cat >"$work/normal-check.lua" <<'LUA'
vim.defer_fn(function()
  vim.fn.writefile({ vim.json.encode({
    diag = vim.diagnostic.is_enabled(),
    no_spell_rule = pcall(vim.api.nvim_get_autocmds, { group = "herdspace_no_spell" }),
  }) }, vim.env.RESULT)
  vim.cmd("qa!")
end, 3000)
LUA
rm -f "$work/normal.json"
(cd "$work" && RESULT="$work/normal.json" python3 "$ROOT/tests/pty_run.py" "$NVIM_LIMIT" '' nvim normal.lua "+luafile $work/normal-check.lua" >"$work/normal.screen" 2>&1)
normal_out="$(cat "$work/normal.json" 2>/dev/null)"
contains "$normal_out" '"diag":true' 'herdspace editor normal shows the warnings'
contains "$normal_out" '"no_spell_rule":false' 'herdspace editor normal adds no rule against the spell marks'
[ -n "$normal_out" ] || tail -c 1500 "$work/normal.screen" | tr -cd '[:print:]\n' | sed 's/^/  screen: /'
rm -f "$HOME/.config/herdspace/editor"

# Over SSH, "yy" sends the line as OSC 52 to the outer terminal, and "p"
# pastes the same line back with no question to the terminal.
printf 'copy me\n' >"$work/copy.txt"
cat >"$work/copy.lua" <<'LUA'
vim.defer_fn(function()
  vim.cmd("normal! yyp")
  vim.fn.writefile({ vim.json.encode({
    provider = vim.g.clipboard and vim.g.clipboard.name or "",
    lines = vim.api.nvim_buf_line_count(0),
  }) }, vim.env.RESULT)
  vim.defer_fn(function() vim.cmd("qa!") end, 300)
end, 3000)
LUA
rm -f "$work/copy.json" "$work/copy.raw"
(cd "$work" && RESULT="$work/copy.json" PTY_RAW="$work/copy.raw" python3 "$ROOT/tests/pty_run.py" "$NVIM_LIMIT" '' env SSH_CONNECTION='10.0.0.1 1 10.0.0.2 22' nvim copy.txt "+luafile $work/copy.lua" >/dev/null 2>&1)
copy_out="$(cat "$work/copy.json" 2>/dev/null)"
contains "$copy_out" '"provider":"herdspace OSC 52"' 'over SSH the editor copies with OSC 52'
contains "$copy_out" '"lines":2' 'over SSH p pastes the line that yy copied'
if LC_ALL=C grep -q "]52;c;$(printf 'copy me\n' | base64)" "$work/copy.raw" 2>/dev/null; then
  pass 'over SSH yy sends the line to the outer terminal'
else
  fail 'over SSH yy sends the line to the outer terminal'
fi
# With no SSH and no Herdr, the editor keeps the clipboard of LazyVim.
rm -f "$work/copy.json"
(cd "$work" && RESULT="$work/copy.json" python3 "$ROOT/tests/pty_run.py" "$NVIM_LIMIT" '' env -u SSH_CONNECTION -u TERM_PROGRAM nvim copy.txt "+luafile $work/copy.lua" >/dev/null 2>&1)
contains "$(cat "$work/copy.json" 2>/dev/null)" '"provider":""' 'with no SSH the editor keeps the system clipboard'

# Herdr itself. This server is throwaway, so a stop is safe.
server_up() { case "$(herdr workspace list 2>/dev/null)" in *workspace_list*) return 0 ;; *) return 1 ;; esac; }
if ! server_up; then
  nohup herdr server >/dev/null 2>&1 &
  for _ in $(seq 1 40); do server_up && break; sleep 0.25; done
fi
check 'herdr server answers' server_up
contains "$(herdr server reload-config 2>&1)" '"diagnostics":[]' 'herdr accepts its configuration'
# Each mode of herdspace mode gives a configuration that the real Herdr takes.
# python3 -B writes no __pycache__ in lib/, or the next setup copies it, and the
# check that a second run changes nothing fails.
for look_mode in auto light; do
  herdspace mode "$look_mode" >/dev/null 2>&1
  contains "$(herdr server reload-config 2>&1)" '"diagnostics":[]' "herdr accepts the configuration of the mode ${look_mode}"
  got="$(python3 -I -B -c "import sys; sys.path.insert(0, sys.argv[1]); from hopen import mode; print(mode.current(sys.argv[2]))" "$ROOT/lib" "$HOME" 2>&1)"
  [ "$got" = "$look_mode" ] && pass "hopen reads the mode ${look_mode}" || fail "hopen reads the mode ${look_mode}: ${got}"
done
herdspace mode dark >/dev/null 2>&1
cmp -s "$ROOT/config/herdr/config.toml" "$HOME/.config/herdr/config.toml" && pass 'the dark mode gives back the configuration of the setup' || fail 'the dark mode gives back the configuration of the setup'
contains "$(herdr plugin list 2>&1)" 'herdr.auto-title' 'auto title installed'
for _ in $(seq 1 40); do pgrep -f "$HOME/.config/herdr/plugins" >/dev/null && break; sleep 0.25; done
check 'auto title runs' pgrep -f "$HOME/.config/herdr/plugins"
ints="$(herdr integration status 2>&1)"
contains "$ints" 'claude: current' 'claude integration'
contains "$ints" 'pi: current' 'pi integration'
check 'claude skill' test -s "$HOME/.claude/skills/herdr/SKILL.md"
check 'pi skill' test -s "$HOME/.pi/agent/skills/herdr/SKILL.md"
contains "$(herdr-update-check --now; echo DONE)" DONE 'update check runs'

# The swap keys, from a real client: the focus moves with the pane, each swap
# needs the prefix, and a swap at the edge does nothing. kH and kL are the same
# keys in the kitty keyboard protocol, as Ghostty sends them.
swaps="$(python3 "$ROOT/tests/swap_keys.py" hb-swap H L L L H H H kL kH 2>&1 | tr '\n' '|')"
if [ "$swaps" = '*p1 p3 p2|*p1 p3 p2|p3 *p1 p2|p3 p2 *p1|p3 p2 *p1|p3 *p1 p2|*p1 p3 p2|*p1 p3 p2|p3 *p1 p2|*p1 p3 p2|' ]; then
  pass 'the swap keys move the focused pane each time'
else
  fail "the swap keys move the focused pane each time: got [${swaps:0:300}]"
fi

# hopen creates each project once.
mkdir -p "$work/list/one" "$work/list/two"
cat >"$work/list/t.code-workspace" <<JSON
{
  // comment
  "folders": [ { "name": "first", "path": "./one" }, { "path": "./two" }, { "path": "./gone" }, ],
}
JSON
labels() { HERDR_SESSION=hb-test herdr workspace list | hjson 'result.workspaces[].label'; }
hopen hb-test --file "$work/list/t.code-workspace" --no-attach >/dev/null 2>&1
one="$(labels)"
hopen hb-test --file "$work/list/t.code-workspace" --no-attach >/dev/null 2>&1
contains "$one" 'hb-test,first,two' 'hopen creates the projects'
tpl_out="$(hopen hb-test --file "$work/list/t.code-workspace" --template code --no-attach 2>&1)"
contains "$tpl_out" 'splits only new projects' 'hopen says why --template splits no project that exists'
contains "$tpl_out" 'hopen --apply code' 'hopen names hopen --apply for a project that exists'
contains "$(labels)" "$one" 'hopen adds nothing on a second run'
if [ "$(labels)" = "$one" ]; then pass 'hopen list is unchanged'; else fail 'hopen list is unchanged'; fi
# ESC and a space are the bytes of Alt+Space, the prefix. Then q leaves the session.
attach="$(python3 "$ROOT/tests/pty_run.py" 8 '\x1b q' hopen hb-test --file "$work/list/t.code-workspace" 2>&1; echo "status=$?")"
contains "$attach" 'status=0' 'hopen attaches and detach exits'
herdr session stop hb-test >/dev/null 2>&1
sleep 1
herdr session delete hb-test >/dev/null 2>&1

# hopen --all and --list find each list in the home folder.
mkdir -p "$HOME/hb-all-two/app" "$HOME/hb-all-one-dir"
printf '{ "folders": [ { "name": "x", "path": "./hb-all-one-dir" } ] }\n' >"$HOME/hb-all-one.code-workspace"
printf '{ "folders": [ { "name": "app", "path": "./app" } ] }\n' >"$HOME/hb-all-two/hb-all-two.code-workspace"
listed="$(hopen --list 2>&1)"
contains "$listed" 'hb-all-one' 'hopen --list finds a list in the home folder'
contains "$listed" 'hb-all-two' 'hopen --list finds a list in a project folder'
contains "$listed" 'stopped' 'hopen --list shows a stopped session'
hopen --all >/dev/null 2>&1
labels_of() { HERDR_SESSION="$1" herdr workspace list | hjson 'result.workspaces[].label'; }
contains "$(labels_of hb-all-one)" 'hb-all-one,x' 'hopen --all opens the first list'
contains "$(labels_of hb-all-two)" 'hb-all-two,app' 'hopen --all opens the second list'
first="$(labels_of hb-all-one)"
hopen --all >/dev/null 2>&1
if [ "$(labels_of hb-all-one)" = "$first" ]; then pass 'hopen --all adds nothing on a second run'; else fail 'hopen --all adds nothing on a second run'; fi
contains "$(hopen --list 2>&1)" 'running' 'hopen --list shows a running session'
attach_all="$(python3 "$ROOT/tests/pty_run.py" 8 '\x1b q' hopen --all hb-all-two 2>&1; echo "status=$?")"
contains "$attach_all" 'status=0' 'hopen --all attaches to the named session'
contains "$(hopen --all no-such-list 2>&1)" 'No project list' 'hopen --all rejects an unknown name'

# hopen --find and --grep open a file, or a search result at its line.
mkdir -p "$work/hb-find/src"
printf 'one\ntwo needle()\n' >"$work/hb-find/src/a.txt"
found="$(cd "$work/hb-find" && python3 "$ROOT/tests/pty_run.py" 6 '\r' env TERM=xterm-256color EDITOR='echo OPENED' hopen --find 2>&1)"
contains "$found" 'OPENED src/a.txt' 'hopen --find opens the chosen file in the editor'
found="$(cd "$work/hb-find" && python3 "$ROOT/tests/pty_run.py" 6 '\r' env TERM=xterm-256color EDITOR='echo OPENED' hopen --grep 'needle()' 2>&1)"
contains "$found" 'OPENED +2 src/a.txt' 'hopen --grep opens the file at the line of the result'

# --with-ignored searches only the chosen folders, with the files that
# .gitignore names, but never a folder of dependencies inside them.
mkdir -p "$work/hb-ign/src" "$work/hb-ign/build/logs" "$work/hb-ign/build/node_modules/x" "$work/hb-ign/node_modules/y"
git -C "$work/hb-ign" init -q
printf 'build/\nnode_modules/\n' >"$work/hb-ign/.gitignore"
echo 'needle src' >"$work/hb-ign/src/a.txt"
echo 'needle log' >"$work/hb-ign/build/logs/run.log"
echo 'needle dep' >"$work/hb-ign/build/node_modules/x/dep.js"
ign_find() { (cd "$work/hb-ign" && python3 "$ROOT/tests/pty_run.py" 6 '\r' env TERM=xterm-256color FZF_DEFAULT_OPTS="--query $1" EDITOR='echo OPENED' hopen --find "${@:2}" 2>&1); }
contains "$(ign_find run.log --with-ignored build)" 'OPENED build/logs/run.log' 'hopen --find --with-ignored opens an ignored file'
mkdir -p "$work/hb-ign/-x" && echo 'dash' >"$work/hb-ign/-x/dash.txt"
contains "$(ign_find dash.txt --with-ignored -x)" 'OPENED ./-x/dash.txt' 'hopen --with-ignored reads a folder name with a dash as a folder'
case "$(ign_find run.log)" in *OPENED*) fail 'hopen --find skips the ignored files' ;; *) pass 'hopen --find skips the ignored files' ;; esac
case "$(ign_find dep.js --with-ignored build)" in *OPENED*) fail 'hopen --with-ignored skips node_modules' ;; *) pass 'hopen --with-ignored skips node_modules' ;; esac
found="$(cd "$work/hb-ign" && python3 "$ROOT/tests/pty_run.py" 6 '\r' env TERM=xterm-256color EDITOR='echo OPENED' hopen --grep 'needle' --with-ignored build 2>&1)"
contains "$found" 'OPENED +1 build/logs/run.log' 'hopen --grep --with-ignored finds text in an ignored file'
ign_pal="$(cd "$work/hb-ign" && python3 "$ROOT/tests/pty_run.py" 6 'ignored\r' env TERM=dumb HERDR_ACTIVE_PANE_ID=w1:p1 HERDR_ACTIVE_PANE_CWD="$work/hb-ign" hopen --palette 2>&1)"
contains "$ign_pal" ') build/logs' 'the palette offers the ignored folders'
case "$ign_pal" in *node_modules*) fail 'the palette offers no folder of dependencies' ;; *) pass 'the palette offers no folder of dependencies' ;; esac

# hopen --palette shows the actions, and runs the chosen one.
pal="$(cd "$work" && python3 "$ROOT/tests/pty_run.py" 6 'ports\r' env TERM=dumb hopen --palette 2>&1)"
contains "$pal" 'Find a file' 'the palette offers to find a file'
contains "$pal" 'Open the list' 'outside Herdr, the palette offers each list'
case "$pal" in *PORT*ADDRESS* | *'listens on'*) pass 'the palette runs the chosen action' ;; *) fail "the palette runs the chosen action: ${pal:0:300}" ;; esac
# In fzf, the palette looks like a Herdr popup, with each group in its own
# color, and a choice still runs the right action. With NO_COLOR, the lines
# have no colors of the groups.
pal="$(cd "$work" && PTY_RAW="$work/pal.raw" python3 "$ROOT/tests/pty_run.py" 6 "'Network\r" env TERM=xterm-256color hopen --palette 2>&1)"
case "$pal" in *PORT*ADDRESS* | *'listens on'*) pass 'in fzf, the palette runs the chosen action' ;; *) fail "in fzf, the palette runs the chosen action: ${pal:0:300}" ;; esac
if LC_ALL=C grep -aq '38;2;255;184;108' "$work/pal.raw"; then pass 'the palette shows the Files group in its color'; else fail 'the palette shows the Files group in its color'; fi
(cd "$work" && PTY_RAW="$work/pal-plain.raw" python3 "$ROOT/tests/pty_run.py" 4 '\x1b' env TERM=xterm-256color NO_COLOR=1 hopen --palette >/dev/null 2>&1)
if LC_ALL=C grep -aq '38;2;255;184;108' "$work/pal-plain.raw"; then fail 'with NO_COLOR, the palette has no group colors'; else pass 'with NO_COLOR, the palette has no group colors'; fi
pal="$(cd "$work" && python3 "$ROOT/tests/pty_run.py" 4 '\r' env TERM=dumb HERDR_ACTIVE_PANE_ID=w1:p1 hopen --palette 2>&1)"
contains "$pal" 'with the template code' 'in a Herdr popup, the palette offers the templates'
lacks "$pal" 'Open the list' 'in a Herdr popup, the palette does not offer to attach to a list'
check 'Herdr has the palette key' grep -qF -- 'hopen\" --palette' "$HOME/.config/herdr/config.toml"

# The palette groups, and the actions that change Herdr.
pal="$(cd "$work" && env -u HERDR_PANE_ID -u HERDR_ACTIVE_PANE_ID hopen --palette --print)"
contains "$pal" 'Projects: Open the list' 'the palette shows each action with its group'
contains "$pal" 'Help: Show the keys' 'the palette has a help group'
lacks "$pal" 'Layout: Split right' 'outside Herdr, the palette has no Herdr layout actions'
mkdir -p "$work/hb-pal" && git -C "$work/hb-pal" init -q
pal_ws_json="$(herdr workspace create --cwd "$work/hb-pal" --label hb-pal --no-focus)"
pal_ws="$(printf '%s' "$pal_ws_json" | hjson result.workspace.workspace_id)"
pal_tab="$(printf '%s' "$pal_ws_json" | hjson result.tab.tab_id)"
pal_pane="$(printf '%s' "$pal_ws_json" | hjson result.root_pane.pane_id)"
in_pal() { (cd "$work/hb-pal" && python3 "$ROOT/tests/pty_run.py" 16 "$1" env TERM=dumb HERDR_ACTIVE_PANE_ID="$pal_pane" HERDR_ACTIVE_WORKSPACE_ID="$pal_ws" HERDR_ACTIVE_TAB_ID="$pal_tab" HERDR_ACTIVE_PANE_CWD="$work/hb-pal" hopen --palette 2>&1); }
pal="$(cd "$work/hb-pal" && HERDR_ACTIVE_PANE_ID="$pal_pane" HERDR_ACTIVE_WORKSPACE_ID="$pal_ws" hopen --palette --print)"
contains "$pal" 'Git: New worktree for an agent' 'in a git folder in Herdr, the palette has the git actions'
contains "$pal" 'Layout: Split right' 'in Herdr, the palette has the layout actions'
nogit="$(mktemp -d)"
lacks "$(cd "$nogit" && HERDR_ACTIVE_PANE_ID="$pal_pane" hopen --palette --print)" 'Git: New worktree' 'outside a git folder, the palette has no git actions'
panes_in() { herdr pane list | hjson "result.panes[tab_id=$1].pane_id" --count; }
tabs_in() { herdr tab list --workspace "$1" | hjson 'result.tabs[].label'; }
in_pal 'split-right\r' >/dev/null
[ "$(panes_in "$pal_tab")" = 2 ] && pass 'the palette splits the pane' || fail "the palette splits the pane: $(panes_in "$pal_tab") panes"
in_pal 'close-pane\r\r' >/dev/null
[ "$(panes_in "$pal_tab")" = 2 ] && pass 'the palette asks before it closes a pane, and the default is no' || fail "the palette asks before it closes a pane: $(panes_in "$pal_tab") panes"
in_pal 'rename-tab\rhb-renamed\r' >/dev/null
for _ in $(seq 1 20); do case "$(tabs_in "$pal_ws")" in *hb-renamed*) break ;; esac; sleep 0.25; done
contains "$(tabs_in "$pal_ws")" 'hb-renamed' 'the palette renames the tab'
before="$(tabs_in "$pal_ws")"
in_pal 'close-tab\r\r' >/dev/null
[ "$(tabs_in "$pal_ws")" = "$before" ] && pass 'the palette asks before it closes a tab, and the default is no' || fail 'the palette asks before it closes a tab'
in_pal 'new-tab\r' >/dev/null
[ "$(tabs_in "$pal_ws" | tr ',' '\n' | wc -l | tr -d ' ')" = 2 ] && pass 'the palette opens a new tab' || fail "the palette opens a new tab: $(tabs_in "$pal_ws")"
# A word after the action chooses the place of the program, as Ctrl+S and
# Ctrl+T do in fzf.
contains "$(in_pal '\r')" 'A word after the action opens a program in another place' 'in Herdr, the numbered menu names the place words'
in_pal 'edit down\r' >/dev/null
for _ in $(seq 1 20); do [ "$(panes_in "$pal_tab")" = 3 ] && break; sleep 0.25; done
[ "$(panes_in "$pal_tab")" = 3 ] && pass 'edit down opens the editor in a split below' || fail "edit down opens the editor in a split below: $(panes_in "$pal_tab") panes"
in_pal 'edit tab\r' >/dev/null
for _ in $(seq 1 20); do case "$(tabs_in "$pal_ws")" in *edit*) break ;; esac; sleep 0.25; done
contains "$(tabs_in "$pal_ws")" 'edit' 'edit tab opens the editor in a new tab'
# Close the two editors again, so that their first start does not slow the
# next checks.
edit_tab="$(herdr tab list --workspace "$pal_ws" | hjson 'result.tabs[label=edit].tab_id' --first)"
[ -z "$edit_tab" ] || herdr tab close "$edit_tab" >/dev/null 2>&1
herdr pane list | hjson "result.panes[tab_id=$pal_tab][pane_id!=$pal_pane].pane_id" --last | while read -r p; do [ -z "$p" ] || herdr pane close "$p" >/dev/null 2>&1; done
grep -qx edit "${XDG_CACHE_HOME:-$HOME/.cache}/herdspace/palette-recent" && pass 'the recent list keeps the action without the place' || fail 'the recent list keeps the action without the place'
# Read a Markdown file: the menu lists the .md files, and the file opens in a
# new tab with its name. The word "tab" chooses the place, so the menu
# "Where?" does not ask.
printf '# Notes\n' >"$work/hb-pal/NOTES.md"
contains "$(cd "$work/hb-pal" && HERDR_ACTIVE_PANE_ID="$pal_pane" hopen --palette --print)" 'Files: Read a Markdown file, rendered' 'the palette offers to read a Markdown file'
in_pal 'read-md tab\r1\r' >/dev/null
for _ in $(seq 1 20); do case "$(tabs_in "$pal_ws")" in *NOTES.md*) break ;; esac; sleep 0.25; done
contains "$(tabs_in "$pal_ws")" 'NOTES.md' 'read-md opens the Markdown file in a new tab'
# The tab runs the reader of hopen: the heading, rendered, and the status line.
notes_tab="$(herdr tab list --workspace "$pal_ws" | hjson 'result.tabs[label=NOTES.md].tab_id' --first)"
notes_pane="$(herdr pane list | hjson "result.panes[tab_id=$notes_tab].pane_id" --first)"
for _ in $(seq 1 40); do herdr pane read "$notes_pane" 2>/dev/null | grep -q 'q: quit' && break; sleep 0.25; done
notes_screen="$(herdr pane read "$notes_pane" 2>/dev/null)"
contains "$notes_screen" 'Notes' 'the reader shows the Markdown file'
lacks "$notes_screen" '# Notes' 'the reader renders the heading'
contains "$notes_screen" 'q: quit' 'the reader shows its keys'
# Quick open, like Cmd+P in VS Code. A file of code opens in the code viewer
# of hopen: from a shell at its prompt in that pane, and q gives the shell
# back. With HOPEN_CODE=editor, as with Ctrl+E, the file opens in Neovim: from
# a shell at its prompt in that pane, and Ctrl+Q gives the shell back. From a
# busy pane, Neovim opens in a split with the focus, the next file opens in the
# same Neovim, and Ctrl+Q closes the files and then the split.
printf 'second\n' >"$work/hb-pal/second.txt"
printf 'notes\n' >"$work/hb-pal/notes.txt"
qo_json="$(herdr tab create --workspace "$pal_ws" --cwd "$work/hb-pal" --label qo --focus)"
qo_tab="$(printf '%s' "$qo_json" | hjson result.tab.tab_id)"
qo_pane="$(printf '%s' "$qo_json" | hjson result.root_pane.pane_id)"
# quick FILE PANE runs quick open from PANE, and chooses FILE. pty_run.py ends
# when hopen ends, so the limit of 20 seconds costs nothing on a fast machine.
# quick_view does the same with the code viewer, the default.
quick() { (cd "$work/hb-pal" && python3 "$ROOT/tests/pty_run.py" 20 '' env TERM=xterm-256color HOPEN_CODE=editor FZF_DEFAULT_OPTS="--query $1 --select-1" HERDR_ACTIVE_PANE_ID="$2" HERDR_ACTIVE_WORKSPACE_ID="$pal_ws" HERDR_ACTIVE_TAB_ID="$qo_tab" HERDR_ACTIVE_PANE_CWD="$work/hb-pal" hopen --quick-open >/dev/null 2>&1); }
quick_view() { (cd "$work/hb-pal" && python3 "$ROOT/tests/pty_run.py" 20 '' env -u HOPEN_CODE TERM=xterm-256color FZF_DEFAULT_OPTS="--query $1 --select-1" HERDR_ACTIVE_PANE_ID="$2" HERDR_ACTIVE_WORKSPACE_ID="$pal_ws" HERDR_ACTIVE_TAB_ID="$qo_tab" HERDR_ACTIVE_PANE_CWD="$work/hb-pal" hopen --quick-open >/dev/null 2>&1); }
focused_in() { herdr pane layout --pane "$1" | hjson result.layout.focused_pane_id; }
fg_of() { herdr pane process-info --pane "$1" 2>/dev/null | hjson 'result.process_info.foreground_processes[].name' --join ' '; }
# shows PANE TEXT waits at most 30 seconds until PANE shows TEXT. A slow
# runner can take that long to start Neovim or the reader.
shows() { for _ in $(seq 1 120); do herdr pane read "$1" 2>/dev/null | grep -q "$2" && return 0; sleep 0.25; done; return 1; }
# quit_editor PANE presses Ctrl+Q until Neovim in PANE ends, at most 40 seconds.
# LazyVim adds its keys late, at VeryLazy, so on a slow runner the first press
# can come before the Ctrl+Q key exists. A new press comes every 2 seconds,
# only while Neovim still runs.
quit_editor() {
  local i
  for i in $(seq 0 159); do
    case "$(fg_of "$1")" in *nvim*) ;; *) return 0 ;; esac
    # Escape first ends a mode or a message that can keep Ctrl+Q from Neovim.
    [ $((i % 8)) -ne 0 ] || { herdr pane send-keys "$1" esc >/dev/null 2>&1; herdr pane send-keys "$1" ctrl+q >/dev/null 2>&1; }
    sleep 0.25
  done
}
sleep 1
quick_view notes.txt "$qo_pane"
shows "$qo_pane" 'q: quit' && pass 'from a shell, quick open shows a file of code in the viewer, in that pane' || { fail 'from a shell, quick open shows a file of code in the viewer, in that pane'; herdr pane read "$qo_pane" 2>/dev/null | tail -8 | sed 's/^/  screen: /'; }
contains "$(herdr pane read "$qo_pane" 2>/dev/null)" '1 notes' 'the viewer shows the line numbers and the text'
[ "$(panes_in "$qo_tab")" = 1 ] && pass 'from a shell, the viewer makes no split' || fail "from a shell, the viewer makes no split: $(panes_in "$qo_tab") panes"
herdr pane send-text "$qo_pane" q >/dev/null
for _ in $(seq 1 40); do case " $(fg_of "$qo_pane") " in *" zsh "* | *" bash "* | *" sh "*) break ;; esac; sleep 0.25; done
case " $(fg_of "$qo_pane") " in *" zsh "* | *" bash "* | *" sh "*) pass 'q in the viewer gives the shell back' ;; *) fail "q in the viewer gives the shell back: $(fg_of "$qo_pane")" ;; esac
sleep 1
quick notes.txt "$qo_pane"
shows "$qo_pane" notes.txt && pass 'from a shell, quick open opens the file in that pane' || fail 'from a shell, quick open opens the file in that pane'
[ "$(panes_in "$qo_tab")" = 1 ] && pass 'from a shell, quick open makes no split' || fail "from a shell, quick open makes no split: $(panes_in "$qo_tab") panes"
quit_editor "$qo_pane"
case " $(fg_of "$qo_pane") " in *" zsh "* | *" bash "* | *" sh "*) pass 'Ctrl+Q in Neovim gives the shell back' ;; *) fail "Ctrl+Q in Neovim gives the shell back: $(fg_of "$qo_pane")"; herdr pane read "$qo_pane" 2>/dev/null | tail -8 | sed 's/^/  screen: /' ;; esac
herdr pane run "$qo_pane" "sleep 600" >/dev/null
for _ in $(seq 1 80); do case "$(fg_of "$qo_pane")" in *sleep*) break ;; esac; sleep 0.25; done
case "$(fg_of "$qo_pane")" in *sleep*) pass 'the pane is busy for the next checks' ;; *) fail "the pane is busy for the next checks: $(fg_of "$qo_pane")" ;; esac
quick notes.txt "$qo_pane"
for _ in $(seq 1 80); do [ "$(panes_in "$qo_tab")" = 2 ] && break; sleep 0.25; done
[ "$(panes_in "$qo_tab")" = 2 ] && pass 'from a busy pane, quick open opens the editor in a split' || fail "from a busy pane, quick open opens the editor in a split: $(panes_in "$qo_tab") panes"
qo_editor="$(focused_in "$qo_pane")"
[ -n "$qo_editor" ] && [ "$qo_editor" != "$qo_pane" ] && pass 'quick open puts the focus on the new editor' || fail "quick open puts the focus on the new editor: $qo_editor"
shows "$qo_editor" notes.txt && pass 'the editor shows the chosen file' || fail 'the editor shows the chosen file'
herdr pane focus --pane "$qo_editor" --direction left >/dev/null 2>&1
quick second.txt "$qo_pane"
shows "$qo_editor" second.txt && pass 'the open editor shows the next file' || fail 'the open editor shows the next file'
[ "$(panes_in "$qo_tab")" = 2 ] && pass 'quick open uses the open editor of the tab' || fail "quick open uses the open editor of the tab: $(panes_in "$qo_tab") panes"
[ "$(focused_in "$qo_pane")" = "$qo_editor" ] && pass 'quick open moves the focus to the open editor' || fail "quick open moves the focus to the open editor: $(focused_in "$qo_pane")"
herdr pane send-keys "$qo_editor" ctrl+q >/dev/null
# Wait until Neovim shows the other file, so that the next Ctrl+Q closes the
# last one. A slow runner needs more time here.
for _ in $(seq 1 60); do herdr pane read "$qo_editor" 2>/dev/null | grep -q 'second.txt' || break; sleep 0.25; done
[ "$(panes_in "$qo_tab")" = 2 ] && pass 'Ctrl+Q closes one file, and the editor stays while a file is open' || fail "Ctrl+Q with two files: $(panes_in "$qo_tab") panes"
shows "$qo_editor" notes.txt || true
herdr pane send-keys "$qo_editor" ctrl+q >/dev/null
# Neovim stops its language servers before it quits, which can take a while
# on a busy runner.
for _ in $(seq 1 160); do [ "$(panes_in "$qo_tab")" = 1 ] && break; sleep 0.25; done
[ "$(panes_in "$qo_tab")" = 1 ] && pass 'Ctrl+Q on the last file closes the split of quick open' || { fail "Ctrl+Q on the last file closes the split: $(panes_in "$qo_tab") panes"; herdr pane read "$qo_editor" 2>&1 | grep -v '^[[:space:]]*$' | sed 's/^/  before: /'; herdr pane send-keys "$qo_editor" esc >/dev/null; herdr pane send-text "$qo_editor" ":ls!" >/dev/null; herdr pane send-keys "$qo_editor" enter >/dev/null; sleep 1; herdr pane read "$qo_editor" 2>&1 | grep -v '^[[:space:]]*$' | tail -12 | sed 's/^/  ls: /'; }
[ "$(focused_in "$qo_pane")" = "$qo_pane" ] && pass 'the focus returns to the old pane' || fail "the focus returns to the old pane: $(focused_in "$qo_pane")"
# A Markdown file opens in the reader of hopen, not in Neovim: from the busy
# pane, in a split on the right. q quits the reader and closes the split.
quick NOTES.md "$qo_pane"
# Wait for the split and its focus: a slow runner makes the split late.
for _ in $(seq 1 120); do [ "$(panes_in "$qo_tab")" = 2 ] && [ "$(focused_in "$qo_pane")" != "$qo_pane" ] && break; sleep 0.25; done
qo_reader="$(focused_in "$qo_pane")"
shows "$qo_reader" 'q: quit' && pass 'quick open shows a Markdown file in the reader' || fail "quick open shows a Markdown file in the reader: $(fg_of "$qo_reader")"
case " $(fg_of "$qo_reader") " in *nvim*) fail 'a Markdown file does not open in Neovim' ;; *) pass 'a Markdown file does not open in Neovim' ;; esac
herdr pane send-text "$qo_reader" q >/dev/null
for _ in $(seq 1 40); do [ "$(panes_in "$qo_tab")" = 1 ] && break; sleep 0.25; done
[ "$(panes_in "$qo_tab")" = 1 ] && pass 'q in the reader closes its split' || fail "q in the reader closes its split: $(panes_in "$qo_tab") panes"
# A file of code opens in the code viewer: from the busy pane, in a split on
# the right. q quits the viewer and closes the split.
quick_view notes.txt "$qo_pane"
for _ in $(seq 1 120); do [ "$(panes_in "$qo_tab")" = 2 ] && [ "$(focused_in "$qo_pane")" != "$qo_pane" ] && break; sleep 0.25; done
qo_viewer="$(focused_in "$qo_pane")"
shows "$qo_viewer" 'q: quit' && pass 'quick open shows a file of code in the viewer, in a split' || fail "quick open shows a file of code in the viewer, in a split: $(fg_of "$qo_viewer")"
case " $(fg_of "$qo_viewer") " in *nvim*) fail 'with no Neovim in the tab, a file of code does not open in Neovim' ;; *) pass 'with no Neovim in the tab, a file of code does not open in Neovim' ;; esac
herdr pane send-text "$qo_viewer" q >/dev/null
for _ in $(seq 1 40); do [ "$(panes_in "$qo_tab")" = 1 ] && break; sleep 0.25; done
[ "$(panes_in "$qo_tab")" = 1 ] && pass 'q in the viewer closes its split' || fail "q in the viewer closes its split: $(panes_in "$qo_tab") panes"
# Search from a popup opens the result like quick open: from the busy pane,
# Neovim opens in a split at the line of the result.
grep_pop() { (cd "$work/hb-pal" && python3 "$ROOT/tests/pty_run.py" 6 '' env -u HERDR_PANE_ID TERM=xterm-256color HOPEN_CODE=editor FZF_DEFAULT_OPTS="--select-1" HERDR_ACTIVE_PANE_ID="$qo_pane" HERDR_ACTIVE_WORKSPACE_ID="$pal_ws" HERDR_ACTIVE_TAB_ID="$qo_tab" HERDR_ACTIVE_PANE_CWD="$work/hb-pal" hopen --grep "$1" >/dev/null 2>&1); }
grep_pop second
for _ in $(seq 1 80); do [ "$(panes_in "$qo_tab")" = 2 ] && break; sleep 0.25; done
[ "$(panes_in "$qo_tab")" = 2 ] && pass 'search from a popup opens the result in a split' || fail "search from a popup opens the result in a split: $(panes_in "$qo_tab") panes"
qo_found="$(focused_in "$qo_pane")"
shows "$qo_found" second.txt && pass 'the split shows the file of the result' || fail 'the split shows the file of the result'
herdr pane send-keys "$qo_found" ctrl+q >/dev/null
for _ in $(seq 1 160); do [ "$(panes_in "$qo_tab")" = 1 ] && break; sleep 0.25; done
# A file name with colons cannot run a command through the line of a result.
# shellcheck disable=SC2016 # The name holds the text $(...) on purpose.
printf 'unique-text-for-names\n' >"$work/hb-pal/"'x:$(touch pwned):y.txt'
grep_pop unique-text-for-names
sleep 3
[ ! -e "$work/hb-pal/pwned" ] && pass 'a file name with colons runs no command from a search result' || fail 'a file name with colons ran a command from a search result'
for p in $(herdr pane list | hjson "result.panes[tab_id=$qo_tab][pane_id!=$qo_pane].pane_id" --lines); do herdr pane close "$p" >/dev/null 2>&1; done
herdr pane send-keys "$qo_pane" ctrl+c >/dev/null 2>&1 || true
# The palette shows a chosen file in the code viewer, in a new tab with the
# name of the file.
contains "$(cd "$work/hb-pal" && HERDR_ACTIVE_PANE_ID="$pal_pane" hopen --palette --print)" 'Files: View a file of code, with its git changes' 'the palette offers the code viewer'
in_pal 'view tab\rsecond.txt\r' >/dev/null
for _ in $(seq 1 40); do case "$(tabs_in "$pal_ws")" in *second.txt*) break ;; esac; sleep 0.25; done
contains "$(tabs_in "$pal_ws")" 'second.txt' 'view opens the file in a new tab'
view_tab="$(herdr tab list --workspace "$pal_ws" | hjson 'result.tabs[label=second.txt].tab_id' --first)"
view_pane="$(herdr pane list | hjson "result.panes[tab_id=$view_tab].pane_id" --first)"
shows "$view_pane" 'q: quit' && pass 'the tab runs the code viewer' || fail 'the tab runs the code viewer'
contains "$(herdr pane read "$view_pane" 2>/dev/null)" '1 second' 'the code viewer shows the file'
[ -z "$view_tab" ] || herdr tab close "$view_tab" >/dev/null 2>&1
# The Herdr integrations in the palette.
pal="$(cd "$work/hb-pal" && HERDR_ACTIVE_PANE_ID="$pal_pane" HERDR_ACTIVE_WORKSPACE_ID="$pal_ws" hopen --palette --print)"
contains "$pal" 'Agents: Show the Herdr integrations' 'the palette shows the integrations'
contains "$pal" 'Agents: Add the Herdr integration for an agent' 'the palette adds an integration'
contains "$pal" 'Agents: Remove the Herdr integration of an agent' 'the palette removes an integration'
lacks "$pal" 'Files: Find a file, and open it' 'in Herdr, quick open replaces the find action'
contains "$(in_pal 'integ-status\r\r')" 'The Herdr integration of each agent program' 'the palette lists the integrations'
contains "$(cd "$work/hb-pal" && HERDR_ACTIVE_PANE_ID="$pal_pane" hopen --palette --print)" 'Files: Quick open' 'the palette offers quick open'
check 'Herdr has the quick open key' grep -qF -- 'hopen\" --quick-open' "$HOME/.config/herdr/config.toml"
contains "$(in_pal 'window\r')" 'Open a new terminal window' 'the palette prints the command for a second window'
grep -qx window "${XDG_CACHE_HOME:-$HOME/.cache}/herdspace/palette-recent" && pass 'the palette remembers the last action' || fail 'the palette remembers the last action'
# The palette shows and changes the editor mode.
rm -f "$HOME/.config/herdspace/editor"
in_pal 'hs-editor\rnormal\r' >/dev/null
[ "$(cat "$HOME/.config/herdspace/editor" 2>/dev/null)" = normal ] && pass 'the palette changes the editor mode' || fail 'the palette changes the editor mode'
rm -f "$HOME/.config/herdspace/editor"
contains "$(in_pal '\r')" 'Recently used' 'the palette shows the recent actions first'
lacks "$(cat "${XDG_CACHE_HOME:-$HOME/.cache}/herdspace/palette-recent")" "$work" 'the recent list holds no paths'
herdr workspace close "$pal_ws" >/dev/null 2>&1 || true

# hopen with no name shows a menu in a terminal: fzf, or a numbered menu.
# Only Enter: if the keys hold a filter too, fzf can take Enter before the
# filter, and pick the first list.
first="$(hopen --complete lists | head -n 1)"
picked="$(python3 "$ROOT/tests/pty_run.py" 6 '\r' env TERM=xterm-256color hopen --no-attach 2>&1)"
contains "$picked" "Session ${first}" 'hopen with no name opens the list chosen in fzf'
nofzf="$work/nofzf"
mkdir -p "$nofzf"
for tool in hopen herdr python3; do ln -sf "$(command -v "$tool")" "$nofzf/$tool"; done
picked="$(python3 "$ROOT/tests/pty_run.py" 6 'hb-all-one\r' env PATH="$nofzf:/usr/bin:/bin" hopen --no-attach 2>&1)"
contains "$picked" 'Open which list' 'with no fzf, hopen shows a numbered menu'
contains "$picked" 'Session hb-all-one' 'the numbered menu opens the list with that name'
contains "$(python3 "$ROOT/tests/pty_run.py" 6 'no-such\r' env PATH="$nofzf:/usr/bin:/bin" hopen --no-attach 2>&1)" 'No item no-such' 'the numbered menu rejects an unknown name'
contains "$(hopen </dev/null 2>&1; echo "status=$?")" 'status=2' 'with no terminal, hopen with no name prints the usage'
contains "$(python3 "$ROOT/tests/pty_run.py" 6 'hb-all-one\r' env TERM=dumb hopen --no-attach 2>&1)" 'Open which list' 'with TERM=dumb, hopen shows the numbered menu'

# hopen <folder> opens one folder with no list, or the list in the folder.
mkdir -p "$work/hb folder" "$work/hb-listed/app"
(cd "$work/hb folder" && hopen . --no-attach >/dev/null 2>&1)
contains "$(labels_of hb-folder)" 'hb-folder' 'hopen . opens the current folder as a session'
hopen "$work/hb folder" --no-attach >/dev/null 2>&1
if [ "$(labels_of hb-folder)" = "hb-folder" ]; then pass 'hopen . adds nothing on a second run'; else fail 'hopen . adds nothing on a second run'; fi
printf '[[project]]\nname = "app"\npath = "app"\n' >"$work/hb-listed/herdspace.toml"
hopen "$work/hb-listed" --no-attach >/dev/null 2>&1
contains "$(labels_of hb-listed)" 'hb-listed,app' 'hopen <folder> uses the list in the folder'
contains "$(hopen "$work/no-such-folder" 2>&1)" 'No folder' 'hopen <folder> rejects a missing folder'
mkdir -p "$work/hb-claim"
printf 'session = "hb-all-one"\n' >"$work/hb-claim/herdspace.toml"
contains "$(hopen "$work/hb-claim" --no-attach 2>&1)" 'which' 'a list in a folder cannot take the session of another list'
for name in hb-folder hb-listed; do
  herdr session stop "$name" >/dev/null 2>&1
done
for name in hb-all-one hb-all-two; do
  herdr session stop "$name" >/dev/null 2>&1
done
sleep 1
for name in hb-all-one hb-all-two; do
  herdr session delete "$name" >/dev/null 2>&1
done
rm -rf "$HOME/hb-all-two" "$HOME/hb-all-one-dir" "$HOME/hb-all-one.code-workspace"

# Templates split each new workspace into named panes.
if [ ! -f "$HOME/.config/herdr-auto-title/config.env" ]; then pass 'auto title has its default settings'; else fail 'auto title has its default settings'; fi
tlist="$(hopen --templates 2>&1)"
for t in plain code agent grid review; do contains "$tlist" "$t" "template ${t} is listed"; done
mkdir -p "$HOME/hb-tpl/one" "$HOME/hb-tpl/two" "$HOME/hb-tpl/three"
cat >"$HOME/hb-tpl/hb-tpl.code-workspace" <<'JSON'
{
  "folders": [ { "name": "one", "path": "./one" }, { "name": "two", "path": "./two" }, { "name": "three", "path": "./three" } ],
  "settings": { "hopen.template": "agent", "hopen.templates": { "one": "code", "three": "plain", "hb-tpl": "plain" } }
}
JSON
tpl_ws() { HERDR_SESSION=hb-tpl herdr workspace list | hjson "result.workspaces[label=$1].workspace_id" --first; }
pane_labels() { HERDR_SESSION=hb-tpl herdr pane list | hjson "result.panes[workspace_id=$(tpl_ws "$1")].label" --default - --sort; }
hopen hb-tpl --no-attach >/dev/null 2>&1
# Auto Title starts with the session and renames panes it thinks are its own.
sleep 15
contains "$(pane_labels one)" 'agent,editor,git' 'template code makes three named panes'
contains "$(pane_labels two)" 'agent,shell' 'the default template applies to the other folders'
if [ "$(pane_labels three)" = '-' ] || [ "$(pane_labels three | tr ',' '\n' | wc -l | tr -d ' ')" = 1 ]; then pass 'plain keeps one pane'; else fail "plain keeps one pane: $(pane_labels three)"; fi
git_pane() { HERDR_SESSION=hb-tpl herdr pane list | hjson "result.panes[workspace_id=$(tpl_ws one)][label=git].pane_id" --first; }
fg_of() { HERDR_SESSION=hb-tpl herdr pane process-info --pane "$1" | hjson 'result.process_info.foreground_processes[].name' --join ' '; }
sleep 2
contains "$(fg_of "$(git_pane)")" 'lazygit' 'template starts lazygit'
hopen hb-tpl --no-attach >/dev/null 2>&1
contains "$(pane_labels one)" 'agent,editor,git' 'a second run adds no panes'
contains "$(cat "${XDG_STATE_HOME:-$HOME/.local/state}/hopen/hb-tpl.tsv")" '=editor' 'hopen saves the pane IDs'
# A second session writes the same pane IDs to the shared Auto Title file. That
# made Auto Title forget the names of the first session after a restart.
mkdir -p "$HOME/hb-other/one"
cat >"$HOME/hb-other/hb-other.code-workspace" <<'JSON'
{ "folders": [ { "name": "one", "path": "./one" } ], "settings": { "hopen.templates": { "one": "review" } } }
JSON
hopen hb-other --no-attach >/dev/null 2>&1
sleep 8
herdr session stop hb-tpl >/dev/null 2>&1
sleep 1
restart_out="$(hopen hb-tpl --no-attach 2>&1)"
contains "$restart_out" 'programs started again' 'hopen reports the restarted programs'
sleep 3
contains "$(fg_of "$(git_pane)")" 'lazygit' 'lazygit runs again after a stop'
sleep 12
contains "$(pane_labels one)" 'agent,editor,git' 'pane names stay after a stop'
contains "$(hopen hb-tpl --template nope --no-attach 2>&1)" 'No template named nope' 'unknown template is refused'
# --apply runs inside a pane. A new workspace with one pane stands in for it.
newroot="$(HERDR_SESSION=hb-tpl herdr workspace create --cwd "$HOME/hb-tpl" --label applied --no-focus | hjson result.root_pane.pane_id)"
HERDR_SESSION=hb-tpl HERDR_ENV=1 HERDR_PANE_ID="$newroot" hopen --apply grid >/dev/null 2>&1
sleep 8
contains "$(pane_labels applied)" 'agent-1,agent-2,shell,tests' 'apply splits the current tab'
contains "$(HERDR_SESSION=hb-tpl HERDR_ENV=1 HERDR_PANE_ID="$newroot" hopen --apply code 2>&1)" 'has 4 panes' 'apply refuses a tab with many panes'
herdr session stop hb-tpl >/dev/null 2>&1
sleep 1
herdr session delete hb-tpl >/dev/null 2>&1
herdr session stop hb-other >/dev/null 2>&1
sleep 1
herdr session delete hb-other >/dev/null 2>&1
rm -rf "$HOME/hb-other" "${XDG_STATE_HOME:-$HOME/.local/state}/hopen/hb-other.tsv"
rm -rf "$HOME/hb-tpl" "${XDG_STATE_HOME:-$HOME/.local/state}/hopen/hb-tpl.tsv"
rm -rf "$work"

# The list settings: a session name, no parent workspace, an on-open command,
# and extra tabs. A second run adds nothing.
mkdir -p "$HOME/hb-set/web"
printf 'HB_FILE=from-file\nHB_VALUE=from-file\n' >"$HOME/hb-set/web/.env"
cat >"$HOME/hb-set/hb-set.code-workspace" <<'JSON'
{
  "folders": [ { "name": "web", "path": "./web" } ],
  "settings": {
    "hopen.session": "hb-named",
    "hopen.parentWorkspace": false,
    "hopen.onOpen": { "web": "printf '%s %s' \"$HB_VALUE\" \"$HB_FILE\" > opened.txt" },
    "hopen.env": { "web": { "HB_VALUE": "from-env" } },
    "hopen.envFile": { "web": ".env" },
    "hopen.tasks": { "web": { "mark": "printf %s \"$HB_VALUE\" > task-ran.txt" } },
    "hopen.tabs": { "web": [ { "name": "logs", "run": "printf %s \"$HB_VALUE\" > tab-ran.txt" }, { "name": "side", "template": "agent" }, { "template": "grid" } ] }
  }
}
JSON
set_out="$(hopen hb-named --no-attach --trust 2>&1)"
contains "$(hopen --list 2>&1)" 'hb-named' 'hopen.session names the session'
contains "$(labels_of hb-named)" 'web' 'the session has the project'
if [ "$(labels_of hb-named)" = "web" ]; then pass 'hopen.parentWorkspace false adds no parent workspace'; else fail "hopen.parentWorkspace false adds no parent workspace: $(labels_of hb-named)"; fi
contains "$set_out" 'each tab needs a name' 'a tab with no name gives a clear message'
tabs_of() { HERDR_SESSION="$1" herdr tab list --workspace "$(HERDR_SESSION="$1" herdr workspace list | hjson "result.workspaces[label=$2].workspace_id" --first)" | hjson 'result.tabs[].label'; }
# Herdr can show the first tab names for a moment before hopen renames the
# tabs, so wait up to 10 seconds for the names.
for _ in $(seq 1 40); do case "$(tabs_of hb-named web)" in *logs,side*) break ;; esac; sleep 0.25; done
contains "$(tabs_of hb-named web)" 'logs,side' 'hopen.tabs adds the named tabs'
sleep 3
contains "$(cat "$HOME/hb-set/web/opened.txt" 2>/dev/null)" 'from-env from-file' 'hopen.onOpen runs with the hopen.env values and the env file, and env wins'
contains "$(cat "$HOME/hb-set/web/tab-ran.txt" 2>/dev/null)" 'from-env' 'a tab runs its command with the hopen.env values' 
contains "$(HERDR_SESSION=hb-named herdr pane list | hjson 'result.panes[].label' --sort)" 'agent' 'a tab gets its template'
before_tabs="$(tabs_of hb-named web)"
hopen hb-named --no-attach --trust >/dev/null 2>&1
if [ "$(tabs_of hb-named web)" = "$before_tabs" ]; then pass 'a second run adds no tab'; else fail 'a second run adds no tab'; fi

# hopen --task runs a task of the project in a new pane below the current pane.
web_pane="$(HERDR_SESSION=hb-named herdr pane list | hjson 'result.panes[cwd$=/hb-set/web].pane_id' --first)"
task_out="$(cd "$HOME/hb-set/web" && HERDR_SESSION=hb-named HERDR_ENV=1 HERDR_PANE_ID="$web_pane" hopen --task mark --trust 2>&1)"
contains "$task_out" 'runs in a new pane' 'hopen --task opens a pane for the task'
sleep 2
contains "$(cat "$HOME/hb-set/web/task-ran.txt" 2>/dev/null)" 'from-env' 'the task runs in the project folder with the project values'
contains "$(HERDR_SESSION=hb-named herdr pane list | hjson 'result.panes[].label')" 'mark' 'the task pane has the name of the task'

# hopen --ports shows a port, its program, and its project.
# A random port, so that a program that holds a fixed port cannot break the test.
port=$((20000 + RANDOM % 20000))
(cd "$HOME/hb-set/web" && exec python3 -m http.server "$port" --bind 127.0.0.1 >/dev/null 2>&1) &
server_pid=$!
sleep 2
ports="$(hopen --ports 2>&1)"
contains "$ports" "$port" 'hopen --ports shows a port'
contains "$(grep -E "^ *${port} " <<<"$ports")" 'hb-named/web' 'hopen --ports shows the project of the program'
kill "$server_pid" 2>/dev/null

# A list runs its commands only after an approval, and again after a change.
mkdir -p "$HOME/hb-trust/w"
trust_list="$HOME/hb-trust/hb-trust.code-workspace"
printf '{ "folders": [ { "name": "w", "path": "./w" } ], "settings": { "hopen.onOpen": { "w": "touch ran.txt" } } }\n' >"$trust_list"
reset_trust() { herdr session stop hb-trust >/dev/null 2>&1; sleep 1; herdr session delete hb-trust >/dev/null 2>&1; rm -f "$HOME/hb-trust/w/ran.txt"; }
contains "$(hopen hb-trust --no-attach 2>&1 </dev/null)" 'did not use the commands' 'with no terminal, hopen does not run the commands of a new list'
sleep 2
check 'the command did not run' test ! -e "$HOME/hb-trust/w/ran.txt"
reset_trust
hopen hb-trust --no-attach --trust >/dev/null 2>&1 </dev/null
sleep 2
check 'with --trust, the command runs' test -f "$HOME/hb-trust/w/ran.txt"
reset_trust
hopen hb-trust --no-attach >/dev/null 2>&1 </dev/null
sleep 2
check 'an approved list runs its command on a later run' test -f "$HOME/hb-trust/w/ran.txt"
reset_trust
printf '{ "folders": [ { "name": "w", "path": "./w" } ], "settings": { "hopen.onOpen": { "w": "touch ran.txt && echo changed" } } }\n' >"$trust_list"
contains "$(hopen hb-trust --no-attach 2>&1 </dev/null)" 'did not use the commands' 'a changed list needs a new approval'
reset_trust
rm -rf "$HOME/hb-trust" "${XDG_STATE_HOME:-$HOME/.local/state}/hopen/hb-trust.tsv"

# A list that only claims the name of a session never takes it over.
mkdir -p "$HOME/hb-claim"
printf 'session = "hb-named"\n' >"$HOME/hb-claim/herdspace.toml"
printf '{ "folders": [], "settings": { "hopen.session": "hb-named" } }\n' >"$HOME/hb-claim/hb-claim.code-workspace"
contains "$(hopen --list 2>&1)" 'hopen skips' 'a list that claims a used session name is skipped'
rm -rf "$HOME/hb-claim"

# A template name from a list cannot leave the templates folder, and a control
# character in a command shows as "?" in the approval question.
mkdir -p "$HOME/hb-bad/w"
printf '{ "folders": [ { "name": "w", "path": "./w" } ], "settings": { "hopen.templates": { "w": "../../tmp/evil" }, "hopen.onOpen": { "w": "echo \\u001b[2Jhidden" } } }\n' >"$HOME/hb-bad/hb-bad.code-workspace"
bad_out="$(hopen hb-bad --no-attach 2>&1 </dev/null)"
contains "$bad_out" 'is not valid. hopen uses the default' 'a template name with a path is refused'
contains "$(HERDR_SESSION=hb-bad herdr pane list | hjson 'result.panes[].pane_id' --count)" '2' 'the workspaces open with one pane each'
contains "$(printf 'n\n' | python3 "$ROOT/tests/pty_run.py" 6 'n\r' hopen hb-bad --no-attach 2>&1 | cat -v)" 'echo ?[2Jhidden' 'the approval question shows a control character as ?'
herdr session stop hb-bad >/dev/null 2>&1
sleep 1
herdr session delete hb-bad >/dev/null 2>&1
rm -rf "$HOME/hb-bad" "${XDG_STATE_HOME:-$HOME/.local/state}/hopen/hb-bad.tsv"

# herdspace.toml needs Python 3.11 or later.
if python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  mkdir -p "$HOME/hb-toml/app"
  cat >"$HOME/hb-toml/herdspace.toml" <<'TOML'
template = "plain"
on_open = "touch parent-opened.txt"

[[project]]
name = "app"
path = "app"
tabs = [{ name = "logs" }]
TOML
  hopen hb-toml --no-attach --trust >/dev/null 2>&1
  # Give Auto Title time to name the new tab. hopen must keep the name.
  sleep 4
  contains "$(labels_of hb-toml)" 'hb-toml,app' 'herdspace.toml opens its projects'
  contains "$(tabs_of hb-toml app)" 'logs' 'herdspace.toml adds the tabs'
  sleep 2
  check 'herdspace.toml runs the on-open command' test -f "$HOME/hb-toml/parent-opened.txt"
  converted="$(hopen --convert hb-named 2>&1)"
  contains "$converted" 'Wrote' 'hopen --convert writes a herdspace.toml'
  contains "$(cat "$HOME/hb-named/herdspace.toml" 2>/dev/null)" 'name = "logs"' 'the converted file has the tabs'
  contains "$(hopen --list 2>&1)" 'claims the session hb-named' 'the converted list wins over the list that only claims its name'
  contains "$(hopen --convert hb-named 2>&1)" 'exists' 'hopen --convert never replaces a file'
  herdr session stop hb-toml >/dev/null 2>&1
  sleep 1
  herdr session delete hb-toml >/dev/null 2>&1
  rm -rf "$HOME/hb-toml" "$HOME/hb-named" "${XDG_STATE_HOME:-$HOME/.local/state}/hopen/hb-toml.tsv"
else
  pass 'herdspace.toml checks skipped: Python is older than 3.11'
fi
herdr session stop hb-named >/dev/null 2>&1
sleep 1
herdr session delete hb-named >/dev/null 2>&1
rm -rf "$HOME/hb-set" "${XDG_STATE_HOME:-$HOME/.local/state}/hopen/hb-named.tsv"

printf 'RESULT failures=%s\n' "$failures"
[ "$failures" -eq 0 ]
