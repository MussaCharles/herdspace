---
name: herdspace-hopen
description: Change the hopen command or its pane templates in the herdspace repository. Use when you edit bin/hopen, the Python package lib/hopen/, a file in config/templates/, the list file format, the state files, or the Auto Title guard.
---

# Change hopen

`hopen` opens each project of a list as a Herdr workspace in one named Herdr session. It is the Python package `lib/hopen/`, and `bin/hopen` is a short bash file that starts it. `docs/code-layout.md` lists each module. A list is a `herdspace.toml` file, or a VS Code workspace file. The [hopen guide](../../../docs/hopen.md) is the user view. This skill is the code view.

## How it works

1. `find_lists` finds a list at `~/<name>.code-workspace`, `~/<name>/<name>.code-workspace`, or `~/<name>/herdspace.toml`. The session has the name of the file or the folder, unless the list sets `hopen.session` or `session`. If two lists name one session, `herdspace.toml` wins, with a warning.
2. `read_list(FILE, "items")` in `lists.py` reads either format, and returns one line for each workspace and each extra tab: `R` (the parent workspace), `P` (a project), `T` (a tab), and `W` (a warning). The fields are separated by the byte `0x1e`, which no list can hold, so that each field keeps its place. An empty field is `-`, and an empty name is refused. `emit` writes every line and cleans every field, so no field holds a control character. Environment values are `KEY=VALUE` items, separated by the byte `0x1f`. VS Code accepts comments and trailing commas, so the reader removes them before it parses the JSON. `herdspace.toml` needs `tomllib`, so Python 3.11 or later.
3. If the Herdr session is stopped, `Run.start_session` in `sessions.py` starts it.
4. For each folder with no workspace, `hopen` creates a workspace. The first workspace has the name of the session and opens the folder that holds the list file. A list with `parent_workspace = false` (or `hopen.parentWorkspace: false`) has no such workspace.
5. The `onOpen` command runs in the first pane. Then `apply_template` splits the new workspace into named panes, and it starts the program of each pane. Then each extra tab opens, with its own template and command. `prepare_session` gives the `--env` values of the project to each `workspace create`, `tab create`, and `pane split`.
6. `remember_template` writes one line for each workspace to `~/.local/state/hopen/<session>.tsv`: `label<TAB>template<TAB>id=name id=name`. An extra tab has the label `workspace/tab`.
7. After a stopped session starts again, `restart_programs` starts each template program again in a pane that shows only its shell. Herdr keeps the pane IDs after a restart, so `hopen` finds each pane by its ID. If the ID is gone, it uses the label.

`hopen <folder>` (an argument that is `.`, `..`, or has a `/`) goes through `open_folder`. If the folder has a list, `hopen` uses it. If that list names the session of another list, `hopen` stops with an error. Else `run.folder` is set, and the session gets the name of the folder. Each character outside `A-Za-z0-9._-` becomes `-`. Then `prepare_session` makes one `R` line for the folder, with no commands or values.

An env file gives an `F` line just before its `R` or `P` line. An env file cannot set a name in `RISKY` (names that make a program run code). The approval question shows its values, but hides a value whose name matches `SECRET`. `file_hash` adds the values to the checksum, so a change to them asks again. A value in `env` wins over the same name in the file.

A task gives a `K` line after its `R` or `P` line. `hopen --task` finds the project with `project_for_dir` (the deepest project folder that holds the current folder), checks the approval of the list, and splits `HERDR_PANE_ID`, or `HERDR_ACTIVE_PANE_ID` in a popup. Outside Herdr, the task runs in the current terminal with `exec`. With no name and no terminal, `hopen --task` prints the tasks. `ui.choose` is the menu for lists and tasks: fzf, or a numbered menu.

`hopen --palette` runs `lib/hopen/palette/` in Python, and an action that needs hopen again runs the path of `bin/hopen` (`ctx.self_path`). `__init__.py` holds the menu, the recent actions (`menu_rows` puts them first and leaves them out of the full list, so that a search shows each action one time), `then_wait`, and `GROUPS`, the groups in the order of the menu. Each group has a file in `lib/hopen/palette/` with two parts: `items(ctx)` adds its actions with `ctx.add`, and `ACTIONS` maps an ID to the function that runs it. "Change the text size" (`palette/layout.py`) runs Ghostty actions with `osascript` only on macOS with no `SSH_CONNECTION` and a running Ghostty. Elsewhere it shows the Ghostty keys, because a program cannot change the font size of Ghostty with a control sequence, and the server over SSH cannot reach the client. A new action needs a change in one group file only. A new group needs a file and a word in `GROUPS`. Each new command that a person runs at a terminal gets an action in the same pull request (see `AGENTS.md`): a `herdspace` command goes in the herdspace group (`palette/herdspace.py`), with the current value on the right side of the row, and a menu of its choices that runs the command through `then_wait`. Keep each ID the same, because the recent list saves the IDs. `tests/python/test_palette_groups.py` makes sure that each action has exactly one group that runs it. In a Herdr popup (`HERDR_ACTIVE_PANE_ID` set, no `HERDR_PANE_ID`), `then_wait` waits for Enter after an action that prints a result, because the popup closes when its command ends. The key is a `[[keys.command]]` popup in `config/herdr/config.toml`.

`hopen --quick-open` (the Herdr key `Cmd+P`, or `Alt+Space`, then `F`) and a search result from a popup open a file through `panes.open_target`. A Markdown file (`editor.is_markdown`) opens in the reader, `hopen --read`, unless `HOPEN_MARKDOWN=editor` is set or the person pressed `Ctrl+E` (`read=False`). `editor.reader_command` builds the command with `--line` and `--search`, and `editor.hopen_path` finds hopen from `HOPEN_SELF`, which `main.main` sets. The reader runs in the focused shell at its prompt, or else in a new split on the right with `exec`, so that the split closes when the reader quits. Any other file tries these places in order:

1. The focused pane runs Neovim. `drop_in` sends `:drop`.
2. The focused pane is a shell at its prompt. `herdr pane run` starts the editor there.
3. Another pane of the tab runs Neovim.
4. A new split on the right, with `exec env EDITOR`, so that the split closes with Neovim.
 `pane_runs(pane, "editor")` and `pane_runs(pane, "shell")` read `herdr pane process-info`. `place.where` (`right`, `down`, `left`, `up`, or `tab`) skips the order and asks `run_at` for a new editor in that place. The palette sets it from `Ctrl+V`, `Ctrl+S`, and `Ctrl+T` (fzf `--expect`), or from a word after the action in the numbered menu.

The fourth argument of `ctx.add` is the hint at the right of an action: the direct key first, then the prefix key or the command, for example `Cmd+T, Alt+Space C`. A hint or a message that names the prefix gets it from `prefix.now(ctx.home)`, never as fixed text, because `herdspace prefix` can change it. `ctx.add` stores four fields for each action: the ID, the group, the plain line, and the line with colors. fzf shows the line with colors, and the numbered menu the plain line.

`hopen --read` is `reader.py`, and `markdown.py` renders the lines. `Reader` is a subclass of `pager.Pager`, which holds the parts that the code viewer shares: the keys (`keys_of`), the moves (`move_key`, `glide`, `step`), the search (`find`, `next_match`), `ask`, the status line (`status_bar`), the settings and places (`keep`), and the frame loop (`loop`, with the hooks `idle_timeout`, `idle`, and `event`). `pager.py` and `cells.py` import only `ui` of hopen, so that the viewer starts fast: do not import `markdown` or `images` there. The text fills the window, and `w` limits it to `TEXT_WIDTH`. The contents show when the window has 100 columns or more. `<`, `>`, and a mouse drag on the line (SGR mouse reports, `?1002h`) change their width. The reader saves the width, the `w` mode, and the place in each file (at most `PLACES` files) in `~/.cache/herdspace/reader/settings.json`. `images.Terminal` has a thread that reads and shrinks the images, nearest to the screen first (`Reader.near`), and draws Mermaid diagrams with `mmdc` (`Terminal.job`). `MERMAID_LOOK` picks the Mermaid theme and background for each mode of `herdspace mode` (`mode.current`), and the look is part of the cache key of the picture, so a change of mode draws the diagram again. It wakes the main loop through the wake pipe: `i` for an image, `d` for a diagram, `r` for a resize. The main loop sends the prepared images of the next `AHEAD` screens while no key waits. A link carries its URL as an OSC 8 code in its style (`markdown.link_open`), and `wrap` closes it at each style change (`end`). `Page.add` turns the codes into `Page.links` (line to first cell, end cell, URL), and keeps the code only for a web link. A quote copies the links of its inner page. `Reader.follow` opens a link, `visit` opens a Markdown file and records `back`, and `go_history` goes back or forward. Herdr 0.9.5 sends only empty OSC 8 codes to the terminal, so a web link over SSH is copied with OSC 52. `+` and `-` step `Reader.zoom` through `ZOOMS`, which scales both the picture and the height limit of `image_box` (`images.box(..., scale)`). `images.box` keeps the shape of an image within `len(DIACRITICS)` rows, the most that the placeholders can name. The main loop draws at most one frame each `FRAME` (1/60 s). The wheel sets `Reader.target`, and `Reader.step` moves `GLIDE` of the rows that are left in each frame. Any other key stops the glide. While the text moves, a frame sends at most one new image (`Reader.sends`), so that a large image does not hold up the frame. Each placeholder cell names its row and its column, because Herdr redraws only the changed cells. Herdr 0.9.5 does not pass the placeholders on: it sends each image to the outer terminal as raw RGBA (`a=t,f=32`, no compression) when it first shows, so the pixel size of the copy decides the cost of a scroll. Keep `small_copy` working on each platform (`sips`, `magick`, `convert`). Do not drop the column marks. `tests/python/test_reader.py` runs the reader with a fake terminal. Each test gets its own home, and `again()` opens a second reader in the same home to test a kept setting.

`lib/hopen/ui.py` holds the look of every menu, and `lib/hopen/mode.py` holds its colors: one palette for each mode of `herdspace mode` (dark, light, auto). `main.main` calls `mode.apply(mode.current(home))` first, and `apply` sets the colors of `ui`, `paint`, and `markdown`. An empty color is the color of the terminal (`sgr("")`, fzf `-1`). A new color goes in all three palettes, and `tests/python/test_mode.py` checks its contrast. `fzf_command` builds fzf with the colors of the mode, a rounded frame, and a label, and `run_fzf_from` streams a long list into it. `group_color` gives each group of the palette one color, and `dim_folders` shows the folder of a file dim in quick open. With `NO_COLOR` set, `ui_color()` is false, and the menus use no color. Use these functions for a new menu, so that it looks like the others.

`--with-ignored FOLDER` adds the folder to `search_in`. Then `files_command` and `text_command` in `search.py` search only those folders, with `--no-ignore-vcs`, and leave out the folders in `SKIP_DIRS`, such as `node_modules` and `.venv`.

The integration actions of the palette read `herdr integration status` through `integrations()` in `palette/agents.py`, which returns `(name, state)` pairs. A line can have ` (experimental)` after the name.

`hopen --completion zsh|bash` prints a completion script. The script calls `hopen --complete lists|templates|tasks` for the names. The bash script must work with bash 3.2, so it uses no `mapfile` and no `compopt`. `tests/python/test_hopen_list.py` runs it.

`hopen` never closes a workspace, a tab, or a pane.

## Trust

A list can come from another person, so its commands and environment values are not trusted by default. `list_trusted` asks before `hopen` uses them, and it saves the checksum of an approved file in `~/.local/state/hopen/trusted.tsv`. A changed file needs a new approval. With no terminal, only `--trust` approves a list. `find_lists` keeps a list whose own name is the session over a list that only claims the name with `session` or `hopen.session`. Keep both rules when you change the reader.

## Templates

A template is a file `config/templates/<name>.layout`. The setup copies it to `~/.config/hopen/templates`. Each line is one pane: `NAME FROM DIRECTION SIZE COMMAND`. The comment at the top of `config/templates/code.layout` explains each field. `plain` is the default, and it has no file.

If you add a template, add it to `docs/templates.md`, and record its image with `tests/capture-media.sh`.

## The Auto Title guard

The Auto Title plugin also names panes. It keeps a name that a person chose, but every session writes its choices to one shared file, and pane IDs repeat across sessions. After a restart, the plugin can rename a template pane. For `HOPEN_GUARD_SECONDS` (30 by default), `guard_names` runs in the background and puts back each template pane name and each list tab name (`GUARD_TABS`) that changed. `HOPEN_GUARD_SECONDS=0` turns it off. Keep the guard while the plugin uses one shared file for all sessions.

## The Docker and System groups

The views live in `lib/hopen/docker.py` and `lib/hopen/system.py`, and the palette modules only add rows and call them. Each view only reads, and it prints through an `out` argument, so a test collects the lines. A view runs its commands through one function (`docker.docker`, `system.cmd`), and the tests replace it with a stub table. An action shows only when its program exists (`shutil.which`). The palette never asks the Docker daemon, so that it opens fast: a view says how to start Docker when it does not answer. A view picks the command of the system with `system.is_mac()`. On Linux, read `/proc` when a slim image can lack the command (`free`, `ps`).

## Results, slow views, and full-screen tools

`then_wait` shows a result in the popup and returns `BACK` when the person presses Esc, so that `palette()` opens the palette again. An action must return what `then_wait` returns. Wrap a slow command in `ui.Spinner`, which writes to standard error only at a terminal, and only after 0.3 seconds. Open a full-screen program (logs, lazydocker, btop, a live view) with `run_tool`, not `panes.run_at`: Herdr has one focus for all windows of a session, so a new tab or pane with `--focus` moves each window. A test with two clients on one server showed that `herdr workspace focus` and `herdr tab create --focus` move both. In a popup, `run_tool` first asks "Where?" with `choose_place`: the popup, a pane on a side, or a tab, with the last place of the program first (`~/.cache/herdspace/palette-places`). Herdr splits only right and down, so `panes.split_run` makes a pane on the left or above with a split and `herdr pane swap --source-pane NEW --target-pane OLD`: the focus follows the source pane. In the popup, `run_tool` runs the program, and ignores `SIGINT` while it runs, so that `Ctrl+C` stops only the program. Color a result with `lib/hopen/paint.py`, by meaning: `good`, `warn`, `bad`, `name`, `dim`, `title`, and `level` for a value with thresholds. Pad a column first, and color it after, or use `paint.table` for a table with a header, so that the widths stay. Each function returns plain text with `NO_COLOR` or with no terminal, so a test that has no terminal sees plain text. `tests/python/test_paint.py` checks that the colored text with its codes removed is the plain text. In bash, `hs_paint KIND TEXT` of `lib/herdspace/common.sh` uses the same colors. A cleanup asks with `ui.confirm` (default no) and never uses `docker system prune`, `--volumes`, or `--all` outside `docker builder prune`.

## Pitfalls

Each of these mistakes broke `hopen` one time:

- In a split of a line, bash joined two tabs in a row, so an empty field moved the fields after it. For this reason, the reader uses the byte `0x1e` and writes `-` for an empty field. Keep that format: the tests and the state files use it.
- Python `splitlines()` also ends a line at the byte `0x1e`. Split the output of the reader at new lines only.
- A template name from a list must match `[A-Za-z0-9][A-Za-z0-9_-]*`. A name such as `../../x` loads a file from outside the templates folder, and runs its programs with no approval.
- A list can hide terminal escape codes or bidi characters in a name. `emit` shows each control, format, and separator character as `?`. Keep each new field in `emit`.
- An automated security review of each change to the list reader or to the approval found a real problem four times in a row. After such a change, ask for a security review before the merge.
- Before you add a feature, read what Herdr and the installed tools already do. Read `herdr --help` and the Herdr docs. If a tool already does it, use that tool, and install nothing new.
- Put a new function in the module of its part. A module defines functions and values, and runs nothing at its import. A new module needs a row in `docs/code-layout.md`, and unit tests in `tests/python/`.
- `hopen` finds its modules in `../lib/hopen` from its own folder. The setup, `install.sh`, and `tools/release.sh` install or pack the modules with `hopen`. A new place that installs `hopen` must install the modules too.
- A menu gets its items on stdin or as text, so `ui.py` reads the answer from `/dev/tty`. A menu that reads stdin gets an item, not the answer.
- With an empty `TERM`, or `TERM=dumb`, fzf draws nothing. `ui.has_fzf()` is false then, and the menus use the numbered menu.
- `bin/hopen` runs the package with `python3 -I -B`. `-I` keeps out the environment and the current folder, and `-B` writes no `__pycache__` folder next to the installed files, which the uninstall could not remove. `install.sh` copies the `.py` files of `lib/hopen/`, and removes the files that a release no longer ships.
- When you change how a part behaves, compare the old and the new `hopen` on the same input before the merge. The move to Python did this for each module, for example the old `find_lists` and the new one on a home folder with hard cases. Run each compare with `env -i` and a temporary `HOME`, so that it never talks to your own Herdr server.
- Start an outside program with `core.run`, `core.popen`, or `core.exec_program`, never with `subprocess` or `os.execvp` alone. Python raises an error for a missing program, where bash only got a failed command, and `hopen` 0.17.0 stopped with a traceback on a machine with no `git`. `tests/python/test_missing_programs.py` runs `bin/hopen` with a PATH that lacks the outside programs.
- The Python parts must run on Python 3.11. Python 3.11 refuses a backslash inside the braces of an f-string. Use `.format`.
- The bash completion must run on bash 3.2, the bash of macOS. Do not use `mapfile` or `compopt`.
- On macOS, `/var` is a link to `/private/var`, and `lsof` shows the real path. Compare folders with their real paths.
- Small Linux systems have no `ss` and no `lsof`. `--ports` reads `/proc/net/tcp` and `/proc/net/tcp6` on Linux.
- A command line is visible to each user in `ps`. Send an environment value to a child program on stdin or on another file descriptor, not as an argument. `list_trusted` sends the env file values on fd 3 and the question on fd 4 to `trust.py`, because stdin must stay free for the answer.
- A checksum that is not 64 hexadecimal characters means "not approved". An empty checksum must never match.
- A Herdr popup has `HERDR_ACTIVE_PANE_ID` and no `HERDR_PANE_ID`. Use `HERDR_PANE_ID`, else `HERDR_ACTIVE_PANE_ID`, for the pane to split.
- `herdr pane split` gives the focus to the new pane only with `--focus`. `herdr pane focus` takes a direction, not a pane ID, so `focus_pane` steps from the focused pane toward the target through `herdr pane layout`.
- A popup cannot change the folder of the shell under it. `hopen --quick-folder` sends `cd -- <quoted folder>` to that pane with `herdr pane run`, and only when `pane_runs(pane, "shell")` says that the pane is a shell at its prompt. The menu "Where?" is in `places.py`, shared with the live programs of the palette. An action that opens a file, a folder, or a program calls `palette.open_place(ctx, name, label, folder, command, default, popup)`, never `panes.run_at` with a fixed `"tab"`, so that the person can choose a pane. `KEYS` of the palette and of quick open map `ctrl-v`, `alt-v`, `ctrl-s`, `alt-s`, and `ctrl-t` to right, left, down, up, and tab.
- A live view in the palette must close with `q` and `Esc`, not only with `Ctrl+C`: a person tries those keys first, and a popup that ignores them looks stuck. `watch` stops only with `Ctrl+C`, so the GPU view is a bash loop (`system.GPU_VIEW`) with `read -rsn1 -t 1`, which also works in bash 3.2. `tests/python/test_gpu_view.py` sends the keys in a pseudo terminal.
- Herdr zoom fills the tab with one pane, so with three or more panes it hides all of them, not one. To hide one pane and keep its program, `hopen --terminal` uses `herdr pane move PANE --new-tab --label terminal --no-focus`, and brings it back with `herdr pane move PANE --tab TAB --split down --target-pane ABOVE --ratio R --focus`. Herdr keeps the pane ID across a move, and closes a tab when its last pane moves out.
- A key of `type = "shell"` runs its command in the background, with `HERDR_ACTIVE_PANE_ID`, `HERDR_ACTIVE_TAB_ID`, and `HERDR_SOCKET_PATH`. Its output goes nowhere, so show an error with `herdr notification show`.
- Pane and tab IDs repeat across Herdr sessions. A state file that keeps an ID also keeps `HERDR_SOCKET_PATH`.
- Herdr has no option to start a split or a tab with a command. Text that comes before the shell starts gets lost. So `split_run` and `new_tab_run` wait for the prompt of the new pane with `pane_ready` before `herdr pane run`.
- A folder or file name can start with a dash, for example `-x`. fd, rg, and Neovim then read it as an option. `search.search_dir` puts `./` in front of such a name, the file lists keep the `./`, and `editor.open_in_editor` puts `./` in front of a path that starts with a dash. An automated security review found this one.
- A file name can hold any text, also `:` and `$(...)`. For the line of an `rg` result, `hopen` accepts digits only. An automated security review found this one: the line went unquoted into a command for a shell and for Neovim. Quote each value from a file name with `shlex.quote`, and check each number with `panes.digits`.

## Rules

- `hopen` must be safe to run again. A second run adds only the folders with no workspace.
- `hopen` must never close or rename something that a person made.
- Keep the version line `HOPEN_VERSION="dev"`. `tools/release.sh` writes the release tag into it.
- Use only the standard library, and keep `-I` and `-B` when hopen starts Python, so that a file in the current folder cannot change the program.

## Test a change

```bash
tests/run-macos.sh server
```

```bash
tests/run-linux.sh
```

Follow the `herdspace-test` skill to find the sandboxes of the machine. Both run `tests/verify-server.sh`, which opens real lists in a throwaway Herdr session and restarts it. Do not test against the Herdr server of the person, and do not close their panes. If you change a template, run `tests/capture-media.sh`. Before you copy the new images to `docs/media`, look at them.
