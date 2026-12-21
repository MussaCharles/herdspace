---
name: herdspace-hopen
description: Change the hopen command, its screens, or its pane templates in the herdspace repository. Use when you edit bin/hopen, the Python package lib/hopen/ (the palette, quick open, the code viewer, the folder view, the project tree, the Open picker, the Markdown reader, icons, themes), a file in config/templates/, the list file format, the state files, or the Auto Title guard.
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

`--with-ignored FOLDER` adds the folder to `search_in`. Then `files_command` and `text_command` in `search.py` search only those folders, with `--no-ignore-vcs`, and leave out the folders in `SKIP_DIRS`, such as `node_modules` and `.venv`.

The integration actions of the palette read `herdr integration status` through `integrations()` in `palette/agents.py`, which returns `(name, state)` pairs. A line can have ` (experimental)` after the name.

`hopen --completion zsh|bash` prints a completion script. The script calls `hopen --complete lists|templates|tasks` for the names. The bash script must work with bash 3.2, so it uses no `mapfile` and no `compopt`. `tests/python/test_hopen_list.py` runs it.

`hopen` never closes a workspace, a tab, or a pane.

## The parts, and where to read more

Each part has a reference file with its design and its speed rules. Read the file of the part that you change, before you edit it.

| Part | Modules | Reference |
|------|---------|-----------|
| The command palette, quick open, the search, and where a file opens | `palette/`, `quickopen.py`, `places.py`, `panes.py`, `editor.py` | [palette-and-open.md](references/palette-and-open.md) |
| The code viewer and the folder view: search, copy, symbols, folds, blame, the git changes as colors, and the syntax style | `viewer.py`, `folder.py`, `interact.py`, `gitmarks.py`, `blame.py`, `symbols.py`, `outline.py`, `diffview.py`, `syntaxstyle.py`, `neovim.py`, `crumbs.py`, `clipboard.py` | [viewer.md](references/viewer.md) |
| The Markdown reader | `reader.py`, `markdown.py`, `images.py` | [reader.md](references/reader.md) |
| The project tree, the Open picker, workspace icons, and file icons | `tree.py`, `treepane.py`, `previews.py`, `reveal.py`, `opener.py`, `opening.py`, `icons.py` | [tree-open-icons.md](references/tree-open-icons.md) |
| Themes, modes, and the look of the menus | `mode.py`, `themes.py`, `look.py`, `ui.py`, `paint.py` | [look-and-menus.md](references/look-and-menus.md) |

Three rules hold for every screen:

- `viewer.py`, `folder.py`, `tree.py`, and `opener.py` must start fast. Each imports only small modules, and no thread starts before the first frame. A unit test fails when one of them loads a heavy module early.
- A feature that both the viewer and the reader can have goes into `interact.py`, with a hook for what differs. Never copy it into one screen.
- Each new key or command that a person types gets a palette action in the same pull request, an entry in the help of its screen, and a line on the docs page of its task (see `AGENTS.md`).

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
- `bin/hopen` runs the package with `python3 -I -X pycache_prefix=~/.cache/herdspace/pycache/TAG`. `-I` keeps out the environment and the current folder. The prefix keeps the compiled modules out of the installed folder, which the uninstall could not clean, and makes a start about twice as fast as `-B`. The uninstall removes `~/.cache/herdspace`, and the first start of a new release removes the folders of the old releases. `bin/hopen` starts no Python and no subshell before the `exec` (each costs milliseconds on every run): it reads `~/.local/share/herdspace/python`, the Python 3.11 or later that the setup found (`find_python` in `bootstrap/lib/prereqs.sh`, saved by `save_hopen_python`), and uses it when it runs. Otherwise it takes the first `python3` on the `PATH`, and `__main__.py` starts a `python3.N` of 3.11 or later in its place when that `python3` is older: it looks in the folders of the `PATH` first, then in the Homebrew folders (`BREW`), because an older pyenv, conda, or python.org `python3` can come first on the `PATH` (`HOPEN_OLD_PYTHON` stops a loop). `tests/test-python-path.sh` covers this. Other Python calls in tests and bash modules keep `-B`. `install.sh` copies the `.py` files of `lib/hopen/`, and removes the files that a release no longer ships.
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
- Herdr zoom fills the tab with one pane, so with three or more panes it hides all of them, not one. To hide one pane and keep its program, `hopen --terminal` uses `herdr pane move PANE --new-tab --label terminal --no-focus`, and brings it back with `herdr pane move PANE --tab TAB --split down --target-pane ABOVE --ratio R --focus`. Herdr keeps the pane ID across a move, and closes a tab when its last pane moves out. Herdr 0.9.5 refuses a move inside the same tab (`"changed": false`, reason `same_tab`) and still exits 0, so read `move_result.changed`. `lib/hopen/arrange.py` moves a pane next to another pane in the same tab through a new tab for this reason.
- A key of `type = "shell"` runs its command in the background, with `HERDR_ACTIVE_PANE_ID`, `HERDR_ACTIVE_TAB_ID`, and `HERDR_SOCKET_PATH`. Its output goes nowhere, so show an error with `herdr notification show`.
- Pane and tab IDs repeat across Herdr sessions. A state file that keeps an ID also keeps `HERDR_SOCKET_PATH`.
- Herdr has no option to start a split or a tab with a command. Text that comes before the shell starts gets lost. So `split_run` and `new_tab_run` wait for the prompt of the new pane with `pane_ready` before `herdr pane run`.
- A folder or file name can start with a dash, for example `-x`. fd, rg, and Neovim then read it as an option. `search.search_dir` puts `./` in front of such a name, the file lists keep the `./`, and `editor.open_in_editor` puts `./` in front of a path that starts with a dash. An automated security review found this one.
- A file name can hold any text, also `:` and `$(...)`. For the line of an `rg` result, `hopen` accepts digits only. An automated security review found this one: the line went unquoted into a command for a shell and for Neovim. Quote each value from a file name with `shlex.quote`, and check each number with `panes.digits`.

## Rules

- A change of a key, a flag, a palette action, a setting, or a default follows the [docs gate](../../../AGENTS.md#the-docs-gate): fix the reference page and the guide of its area in the same pull request.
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
