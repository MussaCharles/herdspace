# The layout of the code

This page is for people who change herdspace. It says what each file of the code does, and how a command loads its modules. It also says where the setup installs them, and how to add an action or a command. A module is a small file of functions. A command loads its modules at its start.

## The commands and their modules

| Command | Main file | Modules | Installed to |
|---------|-----------|---------|--------------|
| `hopen` | `bin/hopen` | The Python package `lib/hopen/`, with `lib/hopen/palette/` | `~/.local/bin/hopen` and `~/.local/lib/hopen/` |
| `herdspace` | `bin/herdspace` | `lib/herdspace/*.sh` | `~/.local/bin/herdspace` and `~/.local/lib/herdspace/` |
| The setup | `bootstrap.sh` and `bootstrap/platforms/*.sh` | `bootstrap/lib/*.sh` | Not installed. The setup runs from the release folder. |

The main file of `herdspace` holds the help, the options, and the dispatch. `bin/hopen` is a short bash file that starts the Python package. A module defines functions and variables. At its load, it runs nothing. So a test can load one module alone.

## How a command finds its modules

`bin/hopen` and `bin/herdspace` find their modules in `../lib/<name>` from their own folder. They follow a symbolic link to the real file first. If the modules are missing, the command stops with a message that says how to fix it.

The setup installs the modules before the command, so that a new command never runs with old modules. `install.sh` does the same for `hopen`. `tools/release.sh` puts the modules of `hopen` in both archives. The uninstall removes the modules, and `herdspace uninstall` removes its own modules last, because it runs from them.

`bootstrap/lib/common.sh` loads the other shared files of the setup from its own folder. It finds the folder with plain bash, with no outside command, because a test can run it with a PATH of stub commands only.

## hopen

`hopen` is Python, with only the standard library. `bin/hopen` finds `lib/hopen/` and the first `python3` on the `PATH`, and runs `python3 -I -X pycache_prefix=~/.cache/herdspace/pycache/TAG lib/hopen/__main__.py hopen TAG PATH ARGS`: the release tag, the path of `bin/hopen`, and the arguments of the person. `-I` keeps out the environment and the current folder. Python keeps the compiled modules in the cache folder of the release, not in a `__pycache__` folder next to the installed files, and the first start of a new release removes the folders of the old releases. When `python3` is older than 3.11, `__main__.py` starts a `python3.N` of 3.11 or later in its place. `hopen --view` loads only the modules of the viewer, before the rest of hopen, so that it starts fast.

| File | What it does |
|------|--------------|
| `lib/hopen/__main__.py` | The entry point. It loads the package from its own folder by its path, so that no other package named hopen can take its place. |
| `lib/hopen/cli.py` | It starts `main.py`. Its `internal` commands serve the tests and the background guard. |
| `lib/hopen/main.py` | The options and the main steps of `hopen`, and `hopen <folder>`. |
| `lib/hopen/core.py` | The common helpers: names, paths, messages, and the sort order of the locale. |
| `lib/hopen/lists.py` | `read_list` reads one list, a VS Code workspace file or a `herdspace.toml` file. `find_lists` finds the lists of the home folder, and `no_list_message` helps with a name that has no list. |
| `lib/hopen/trust.py` | The approval of the commands and environment values of a list. |
| `lib/hopen/sessions.py` | The Herdr sessions: start one, open the projects of a list, start the programs again, apply a template, and attach. |
| `lib/hopen/templates.py` | The layout templates: find, list, and read one, and the guard of the pane names. |
| `lib/hopen/panes.py` | The Herdr panes: wait for one, split, open a tab, find the editor of a tab, and open a file in it. |
| `lib/hopen/editor.py` | Open a file: in the viewer or the reader to read it, or in the editor of the person (`HOPEN_EDITOR`, `$VISUAL`, `$EDITOR`, then `nano` or `vi`), at the line. |
| `lib/hopen/paint.py` | The colors of the results of the palette, by meaning: good, warning, bad, names, and secondary text. Plain text with `NO_COLOR` or with no terminal. |
| `lib/hopen/ui.py` | The look of the menus, like a Herdr popup, and the questions: a choice, a text, a yes or no, and a pick of folders. |
| `lib/hopen/tasks.py` | `hopen --task`, with the environment of the project. |
| `lib/hopen/search.py` | The commands of `fd`, `find`, and `rg` for the file lists and the text search. |
| `lib/hopen/quickopen.py` | Quick open, like `Ctrl+P` in VS Code, quick open for folders (`hopen --quick-folder`), and the menus of `hopen --find` and `--grep`. |
| `lib/hopen/places.py` | The menu "Where?": where a live program of the palette, or a folder of quick open for folders, opens. It keeps the last place of each in `~/.cache/herdspace/palette-places`. |
| `lib/hopen/markdown.py` | Renders Markdown as lines of terminal text for `hopen --read`: headings, lists, tables, code, quotes, links, simple HTML, and the places of the images. |
| `lib/hopen/reader.py` | `hopen --read`: the reader, with the contents on the left, the search, and the keys. It loads the file again when the file changes. |
| `lib/hopen/viewer.py` | `hopen --view`: the code viewer, with syntax colors, line numbers, the git changes of the file in a background thread, the search, and the keys. It colors only the lines on the screen. |
| `lib/hopen/folder.py` | `hopen --view FOLDER`: the folder list of the viewer. It reads one level with `os.scandir`, runs `git status` in a background thread for the marks and the ignored entries, and shows a file in `viewer.Viewer` in the same terminal. |
| `lib/hopen/opener.py` | `hopen --open`: the picker for a file, a folder, or a workspace. It reads the first entries with `os.scandir` for the first frame, reads a large folder to its end in a thread, and filters the names in memory. It imports only the small modules, so that it starts fast. |
| `lib/hopen/opening.py` | What `hopen --open` does with the choice: open a file as quick open does, open a folder as a Herdr workspace with the tree (or focus the one that has it), open a list as its session, and keep the recent list in `recent.tsv`. |
| `lib/hopen/previews.py` | The preview viewer of a tab: the registry file of the viewer that the tree started, and the mailbox and signal that the tree uses to show its next file in that viewer. Standard library only. |
| `lib/hopen/reveal.py` | The project tree follows the file that a viewer shows: the setting (`hopen --auto-reveal`, `HOPEN_AUTO_REVEAL`, the file `auto-reveal`) and the small file of a tab that a viewer or a reader writes when it shows a file or gets the focus, and that the tree reads when its time changed. |
| `lib/hopen/tree.py` | `hopen --tree-here`: the project tree. It builds on `folder.py`: it reads only the open folders, and a background thread runs `git status`, `git diff --numstat`, and `git check-ignore` for the colors, the letters, and the line counts. Branch mode compares with the default branch. It refreshes after a burst of changes has settled. |
| `lib/hopen/blame.py` | The inline blame of the viewer: `parse` reads `git blame --porcelain` into a `Blame` (the commit of each line), `run` starts git in the thread, `commit_text` gives the text of `gB`. |
| `lib/hopen/symbols.py` | The symbols and the folds of a file, with no language server: `scan(lines, language)` reads the table `DEFS` of `syntax.py` and the blocks of the file (indentation, braces, or headings). The viewer runs it in a thread, and the reader gives its headings as symbols. |
| `lib/hopen/outline.py` | What the viewer and the reader share to move by symbols: the picker of `gs` (`Picker`, `choose`), the rows of the outline pane (`pane_rows`), the help box, and the mixin `Navigate`. A screen gives the hooks `symbol_entries` and `go_symbol`. |
| `lib/hopen/interact.py` | What the code viewer and the Markdown reader share: copy, the copy keys, the selection of lines with `v`, and the selection with the mouse. A screen gives the hooks (`text_at`, `source_line`, `point`, `forget_rows`). |
| `lib/hopen/gitmarks.py` | The git changes of a file as marks (`git diff -U0`), for the viewer and the reader. |
| `lib/hopen/neovim.py` | The color schemes of the Neovim style: Tokyo Night, Catppuccin, Gruvbox, Dracula, Solarized, and One, each with the colors of the token kinds and of the highlight groups of Neovim. `palette(look)` turns the scheme of a look into a palette of `mode.py`, so each screen takes its colors from it. |
| `lib/hopen/syntaxstyle.py` | The settings of the syntax style (`hopen --syntax-style`, `HOPEN_SYNTAX_STYLE`) and of the painted background (`hopen --background`, `HOPEN_BACKGROUND`). |
| `lib/hopen/diffview.py` | The git changes of the viewer as background colors: the setting (`hopen --diff`, `HOPEN_DIFF`, the file `diff`), the hunks of `git diff -U0` with the old text, the changed characters of a pair of lines, and the backgrounds of a theme with their contrast rule. |
| `lib/hopen/scrollpast.py` | The number of lines that the viewer and the folder view scroll past the end of the file: the setting (`hopen --scroll-past`, `HOPEN_SCROLL_PAST`, the file `scroll-past`) and its default of 3. |
| `lib/hopen/crumbs.py` | The path at the top of the viewer, the folder view, and the reader (the breadcrumbs of VS Code): the parts from the root of the git repository, the shrink of the middle folders, the line with the file state, the click on a folder, and the setting `hopen --breadcrumbs`. It finds the root with a walk up the folders, and runs no git command. |
| `lib/hopen/icons.py` | The file and folder icons of the tree, the folder list, and quick open: Nerd Font glyphs in tables that load with the module, looked up by name and then by extension, and the setting `hopen --icons`. Each icon has a color family, and `mode.ICONS` gives each family its color. |
| `lib/hopen/treepane.py` | `hopen --tree`: opens the tree in a pane on the left of the current pane, focuses it, or closes it. It keeps one line for each tab in `~/.local/state/hopen/trees.tsv`. |
| `lib/hopen/syntax.py` | The tokenizer of the code viewer: a table for each language, and a scan of the state of block comments and long strings. |
| `lib/hopen/pager.py` | The pager that the reader and the code viewer share: the keys and the mouse, the header row and the folder view of a click on it, the smooth wheel scroll, the search, the question on the status line, the status line, and the saved settings. |
| `lib/hopen/cells.py` | Terminal text: the color codes, the control characters of a file, and the width of text in cells. It imports nothing of hopen. |
| `lib/hopen/images.py` | The images of `hopen --read`, with the Kitty graphics protocol and Unicode placeholders: each image goes to the terminal once. A thread prepares the images ahead of the scroll, and draws Mermaid diagrams. |
| `lib/hopen/terminal.py` | `hopen --terminal`: shows or hides a terminal below the editor. It moves the pane to its own tab and back with `herdr pane move`, and keeps one line for each tab in `~/.local/state/hopen/terminals.tsv`. |
| `lib/hopen/ports.py` | `hopen --ports`, like the Ports view of VS Code. |
| `lib/hopen/docker.py` | The views of the Docker group of the palette. Each view only reads. |
| `lib/hopen/system.py` | The views of the System group of the palette: disk, memory, CPU, users, uptime, GPU. Each view only reads. |
| `lib/hopen/prefix.py` | The prefix key of Herdr, and `value()`, which reads a value of the Herdr configuration. |
| `lib/hopen/look.py` | The themes and the accent colors of Herdr, with a sample of each, for the palette. |
| `lib/hopen/mode.py` | The colors of the menus, the results, the views, and the reader for each mode of `herdspace mode` (dark, light, and auto) and for each theme. It reads the mode and the theme from the Herdr configuration, chooses the look (`look`), keeps the theme setting of hopen (`hopen --theme`), and has `Watch`, which tells a screen that the look changed. |
| `lib/hopen/themes.py` | The palette of each built-in theme of Herdr: the background, the text, the selection, the accents, and the syntax colors. The values are final, and `tests/python/test_themes.py` checks the contrast of each pair. |
| `lib/hopen/convert.py` | `hopen --convert`: write a `herdspace.toml` file from a VS Code workspace file. |
| `lib/hopen/completion.py` | The shell completion scripts, for zsh and bash. |
| `lib/hopen/palette/__init__.py` | The menu of the command palette, the recent actions, and `GROUPS`, the groups in the order of the menu. |
| `lib/hopen/palette/<group>.py` | One group of actions of the palette, for example `git.py` or `layout.py`. |

### Add an action to the palette

1. Open the file of its group in `lib/hopen/palette/`.
2. In `items(ctx)`, add a line `ctx.add(ID, GROUP, TEXT, HINT)`. The ID must be new, and it must stay the same later, because the recent list saves the IDs.
3. In the table `ACTIONS`, add the ID and the function that runs it. An ID that ends with `:` matches each ID that starts with it, for example `open:` for `open:work`.
4. Run `python3 -B -m unittest discover -s tests/python`. The test `test_palette_groups.py` fails if an action has no group that runs it.

A new group needs a new file with `items` and `ACTIONS`, and its name in `GROUPS` in `__init__.py`.

## The herdspace command

| File | What it does |
|------|--------------|
| `lib/herdspace/common.sh` | The helpers that more than one command uses: the installed and the latest version, and checksums. |
| `lib/herdspace/version.sh` | `herdspace version`, and the notice of a new release. |
| `lib/herdspace/update.sh` | `herdspace update`, which runs the setup of a release again with the saved options. |
| `lib/herdspace/editor.sh` | `herdspace editor`, the editor that herdspace opens for editing. |
| `lib/herdspace/neovim.sh` | `herdspace remove neovim`, and the setup step that removes the Neovim of an older herdspace. |
| `lib/herdspace/keys.sh` | `herdspace keys`, the Ghostty keys of a client. |
| `lib/herdspace/herdrconf.sh` | The saved choices in the Herdr configuration: read, write, check, reload. The setup also loads it, to keep the choices in an update. |
| `lib/herdspace/prefix.sh` | `herdspace prefix`, the prefix key of Herdr. |
| `lib/herdspace/theme.sh` | `herdspace mode`, `herdspace theme`, and `herdspace color`: the light or dark mode, the theme of each mode, and the accent color of Herdr. |
| `lib/herdspace/uninstall.sh` | `herdspace uninstall`, which removes what the setup wrote. |
| `lib/herdspace/tools.sh` | The optional tools: `herdspace add`, `herdspace remove`, and the setup step that offers them and keeps them current. |

### Add a herdspace command

1. Add a file `lib/herdspace/<command>.sh` with a function `cmd_<command>`.
2. In `bin/herdspace`, add a `source` line with a `# shellcheck source=` line above it.
3. Add a line for the command in the `case` at the end of `bin/herdspace`, and in the help at the top.
4. Add a test to `tests/test-herdspace-cmd.sh`.

## The setup

| File | What it does |
|------|--------------|
| `bootstrap/lib/common.sh` | The shared values and options. It loads the next five files. |
| `bootstrap/lib/ui.sh` | The output: colors, marks, lines, boxes, and progress. |
| `bootstrap/lib/files.sh` | The manifest of the installed files, and the install of files and marked blocks. |
| `bootstrap/lib/ask.sh` | The questions about a file that a person changed. |
| `bootstrap/lib/run.sh` | The parts of a run, the summary table, and the next steps. |
| `bootstrap/lib/tools.sh` | The download of pinned repositories, and Homebrew. |
| `bootstrap/lib/prereqs.sh` | The prerequisites step, which starts each run. |
| `bootstrap/lib/server.sh` | The steps of a server, on Linux and macOS. |
| `bootstrap/lib/client.sh` | The steps of a client, on Linux and macOS. |
| `bootstrap/lib/shell.sh` | zsh, Oh My Zsh, Powerlevel10k, the prompt color, and the `herdspace` command. |
| `bootstrap/lib/linux-tools.sh` | The tools from their release pages on Linux, each with its checksum. |
| `bootstrap/lib/service-linux.sh` and `service-macos.sh` | The service that starts the Herdr server. |

A platform script sources only `common.sh`, and then the step files that it needs. The `herdspace-bootstrap` skill lists the functions that a step uses.

## The rules of the Python code

- Use only the standard library. A person installs no package, and no `pip`, `pipx`, or `uv`.
- The code must run on Python 3.11.
- Each module has unit tests in `tests/python/`, with `unittest`.
- A new module needs a row in the table of this page.
- If nobody changed a file of `~/.local/lib/hopen/` that a release no longer ships, an update of the setup removes it. `prune_tree` in `bootstrap/lib/files.sh` does it.

## Check and test a module

shellcheck reads the modules through the main file of each command, with `external-sources=true` in `.shellcheckrc`. Run the command of CI:

```bash
shellcheck -S warning bin/hopen bin/herdr-update-check bin/herdspace bootstrap.sh bootstrap/lib/*.sh bootstrap/platforms/*.sh tests/*.sh tools/*.sh install.sh
```

A unit test imports a module of the package, and calls its functions with no Herdr. A stub `herdr` in the PATH answers like Herdr and records each call. Run the unit tests with `python3 -B -m unittest discover -s tests/python`. `tests/python/test_hopen_list.py` also runs `bin/hopen` for the cases of the launcher. The [testing guide](testing.md) lists each test.
