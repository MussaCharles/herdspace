# Changelog

All notable changes to herdspace are in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.36.1] - 2026-12-21

### Fixed

- The palette actions "Layout: Move the pane ..." and "Layout: Switch the direction of the stack" did nothing, because Herdr does not move a pane inside its own tab. They now move the pane through a new tab, and "Switch the direction of the stack" keeps the order of the two panes (#580).

## [0.36.0] - 2026-12-21

### Added

- Palette actions to move the focused pane to the right of, left of, above, or below its neighbor, and "Layout: Switch the direction of the stack", which changes two panes from one above the other to side by side, and back (#577).

## [0.35.1] - 2026-12-10

### Changed

- The screenshots of the four pane templates (`template-code.png`, `template-agent.png`, `template-grid.png`, and `template-review.png`), `btop.png`, `lazygit.png`, `ncdu.png`, `lazydocker.png`, and `system-memory.png` show the current sidebar. The four template screenshots were the same picture before, and `btop.png` showed an empty popup.
- The screenshot scripts start Ghostty again when it crashes right after the first frame of Herdr (Ghostty 1.3 can exit with SIGSEGV when the CPU is busy), and `tests/capture-media.sh` finds a workspace by its name when `hopen` puts an icon before it.
- The Herdr configuration moves the scrollback in `$EDITOR` to `Alt+Space`, then `Shift+E` (`edit_scrollback`). A test showed that the key `Alt+Space`, then `E`, already ran the project tree, because a command key of the configuration wins over a default key of Herdr. The docs said the opposite. `docs/layout.md` and `docs/keyboard-shortcuts.md` now agree with the configuration.
- The help box (`F1`) has two columns in a window of 80 columns or more, and pages in a pane that is too small for every key: `Space` shows the next page, `b` the page before, and any other key closes the box. Before, a pane narrower than 96 columns showed only the rows that fit.
- The key tables of the viewer, the folder view, the reader, and the tree are only in `docs/keyboard-shortcuts.md`. `docs/files.md` links to them. The page also lists the moving keys that all four screens share (`Ctrl+F`, `Ctrl+B`, `Ctrl+D`, `Ctrl+U`), and why the other keys in conflict stay as they are.
- The Linux setup tries `apt-get install` one more time, after it reads the package lists again, when a package does not download. A package mirror in the middle of a sync can answer 404 for a package that its lists still name. The Release check of 0.34.0 failed so, with only `pass=0 exit=1` in its output.
- A failed run of the Release check prints the step that failed and the end of its log, and each Release check job keeps its full logs as an artifact (`release-check-logs-*`, 14 days). The test images and the test containers run `apt-get` through `tests/apt-retry.sh`: the progress stays quiet, the errors show, and a failed run is tried again up to 3 times, with a line that says so.

## [0.35.0] - 2026-12-10

### Added

- A third syntax style, `lazygit` (`hopen --syntax-style lazygit`, or the palette action "Layout: Choose the syntax colors of the viewer"), next to `herdspace` and `neovim`. It gives the viewer, the folder list, the project tree, and the reader a rounded frame with a title and the place (green with the focus, dim without), a blue chosen row, the two-letter git codes before the names, and the diff colors of `delta`. It keeps the colors of your theme. See [the lazygit style](docs/files.md#the-lazygit-style).
- The project tree follows the file that a viewer of the same tab shows, as the Explorer of VS Code does with `explorer.autoReveal`: it opens the folders down to the file, scrolls to it, and puts its cursor on the row, and the focus stays where it is. It follows when a viewer or a reader shows a new file, and when the focus moves to another viewer pane. A file outside the tree changes nothing. `hopen --auto-reveal on|off`, `HOPEN_AUTO_REVEAL`, and the palette action "Layout: Make the project tree follow the file of the viewer, or not" change the setting. The default is `on`. A viewer writes only its path to one small file of the tab, and the tree reads it with one `stat` in its idle check.
- Task guides in `docs/guides/` (for example `folders.md` and `viewer.md`), one for each feature area (folders and the project tree, the viewer, Markdown, workspaces and Open, panes and layouts, sessions, coding agents, git, the palette and quick open, your editor, themes and looks, tools in panes and popups, and updating and removing). Each guide walks one job from start to end and links the reference pages. `docs/guides/README.md` lists them, `tests/test-guides.sh` fails when the index and the folder differ, and the user skill sends an agent to the guides first for a how-to question.
- The docs gate: a pull request that changes what the docs describe must update the reference page and the guide of its area, and a release waits until every changelog entry matches the docs. `tools/release.sh --preflight` runs `tools/check-docs-gate.sh`, and `AGENTS.md` and the skills describe the manual step.

### Fixed

- The Markdown reader draws inline code, `<code>`, and `<kbd>` in the code color only, with no gray background box, in every look and theme. Fenced code blocks keep their box.
- The key reference of the user skill said that `b` pages up in the project tree. In the tree, `b` shows the branch changes, and `PageUp` or `Ctrl+B` pages up.

### Changed

- One click on a row of the project tree opens a file (in the preview viewer, as `Enter` does) or a folder, and closes an open folder. One click on an entry of the folder view shows a file or goes into a folder. Before, the first click only chose the row, and a second click opened it. The wheel and the keys do not change. A click on an empty row does nothing.
- `/` in the project tree runs quick open in a wider tree pane (100 cells, or 70% of the tab), and gives the old width back when the search closes. The file opens in the preview viewer next to the tree, as `Enter` does. Before, the search was cut off in the narrow pane. Herdr has no call that opens a popup from a pane, so the tree widens its own pane.
- The images of the docs show the current look: the code viewer (git changes, symbols, outline, folds, blame, and the two syntax styles), the project tree with file icons, the Open picker, the workspace icons, the palette, quick open, the search, the Markdown reader, and the videos.
- `docs/files.md` explains why herdspace has a read-only viewer and not an editor.
- A screenshot script stops at once when the Ghostty window is lost, and does not wait out the rest of the run.
- `F1` shows the keys of the folder view, the Markdown reader, the project tree, and the Open picker in a box, as it does in the code viewer (`?` still works in each of them, and the footers say `F1: keys`). The box in the viewer lists `yP`, `yL`, `Esc`, and `Alt+Right`, and a long key name no longer overlaps its text. The palette action "Help: Show the keys" lists quick open and the project tree.
- The keyboard shortcuts page lists every key by program (Herdr, viewer, folder view, reader, tree, Open picker, quick open), the keys that mean two things, and the Linux replacement keys `Ctrl+Alt+Shift+O` and `Ctrl+Alt+Shift+J`. The cheat sheet, "From VS Code", and "From tmux" follow the current features.

## [0.34.0] - 2026-12-09

### Added

- The code viewer finds the symbols of a file with no language server: functions, classes, structs, enums, traits, protocols, extensions, constants, Markdown headings, and the keys of the top two levels of YAML, TOML, and JSON, from a few definition patterns for each language in `lib/hopen/syntax.py`. A definition in a comment or a string does not count, and a method shows under its class. The scan runs in a thread after the first frame (about 0.13 seconds for 100,000 lines).
- `gs` in the viewer and in the Markdown reader opens a list of the symbols (the headings in the reader), filtered while you type, with a kind icon. `]]` and `[[` go to the next and the previous symbol of the top level. The palette actions "Files: Go to a symbol in the viewer" and "Files: Show or hide the outline of the viewer" send these keys to the viewer pane.
- `go` in the viewer shows an outline pane of the symbols at the right of the text, as the Outline of VS Code. It marks the symbol of your place, and `Tab`, `j`, `k`, `Enter`, `Esc`, and a click move in it.
- Folding in the viewer: `za`, `zc`, `zo`, `zM`, and `zR`, as in Neovim. A closed fold shows its first line and the number of the hidden lines. Search, `:`, a symbol, and a jump to a change open the fold that hides their line, and the copy keys copy the text of the file, folded lines included.
- Inline git blame in the viewer: `gb` shows, in dim text after the chosen line, the author, the age, and the subject of its commit (`Jane Doe, 3 days ago · Fix the timeout`), or `Not committed yet`. `gB` shows the whole commit of the line with its message and the diff for the file. The choice is kept, and the palette has an action for each key. `git blame --porcelain` runs once in a thread after the first frame (about 0.1 seconds for 5,000 lines and 1,000 commits), and again after a change on disk or in git, so the first frame and the scroll never wait for it. It follows the mouse click, folds, and the diff colors.
- `F1` and `g?` in the viewer show the keys in a box over the screen, instead of one long line of the status line, which a narrow pane cut.

- A choice of syntax style for the code viewer: `hopen --syntax-style herdspace|neovim`, `HOPEN_SYNTAX_STYLE`, and the palette action "Layout: Choose the syntax colors of the viewer", with a sample of each. The Neovim style has the look of LazyVim: the color schemes Tokyo Night, Catppuccin, Gruvbox, Dracula, Solarized, and One (the one of the theme, else Tokyo Night), and finer token kinds (control flow, storage words, definitions against calls, built-in types, constants, booleans, properties, parameters, string escapes, `TODO`/`FIXME`/`NOTE`/`HACK` badges, and dim operators and punctuation). The tokenizer has the new kinds for every language, behind an argument, so the herdspace style keeps its colors and its speed.
- The Neovim style paints the background of the color scheme over every cell of the screen (the viewer, the folder list, the tree, and the reader), and gives the gutter, the chosen line, the path and the status line, the selection, the search matches, the folds, the outline pane, and the git changes the colors of the groups of Neovim (`LineNr`, `CursorLine`, `StatusLine`, `Visual`, `Search`, `Folded`, `DiffAdd`, `DiffChange`, `DiffDelete`, `DiffText`). A resize leaves no gap, and leaving the viewer sets the colors of the terminal back. `hopen --background auto|on|off`, `HOPEN_BACKGROUND`, and a palette action set the painted background on its own, in either style. A full-screen painted frame takes about 0.4 ms, and a frame of a scroll about 0.07 ms.

### Changed

- In the viewer, `]]` and `[[` now go to the next and the previous symbol, so two `]` in a row no longer go to two changes. Press another key between them, or use `]` once for each change.

## [0.33.0] - 2026-12-09

### Added

- The Markdown reader has the features of the code viewer, from one shared module: the copy keys (`yy`, `yp`, `yl`, and `ys` for the Markdown source), `v` to select lines, the mouse selection that copies when the drag ends, the strip of the git changes, and the scroll past the end of the file. A copy from the rendered view has no escape codes, image lines, or box drawing. `m` switches between the rendered reader and the source in the code viewer at the same place, and the palette action "Files: View the source of a Markdown file" opens the source.

- The code viewer shows the git changes as background colors, as the diff view of VS Code does: a green background for an added line, a soft green for a changed line with a stronger green on the changed characters, and the lines that git removed as lines of their own with a red background and no line number. The strip in the gutter stays. `D` goes through three modes (the full diff, the backgrounds only, and the strip only), and `hopen --diff full|colors|strip`, `HOPEN_DIFF`, and the palette action "Layout: Choose how the viewer shows the git changes" set the mode. The colors come from the theme. A copy, a search, and a selection never take the deleted lines.

- Select text in the code viewer with the mouse, and copy it when you let go of the button. Drag with the left button from one cell to another, across lines. The selected cells show in the selection color of the theme. The viewer copies the text of the file, with no line numbers, git marks, or header, and says `Copied 3 lines`. A double click selects a word, a triple click selects a line, a drag past the top or the bottom scrolls, and `Esc` or a click with no drag clears the selection. The copy uses OSC 52 and the clipboard commands, as the copy keys do. `Shift` with the drag leaves the selection to the terminal. The `v` selection of lines uses the same color. A drag event and its frame take about 0.16 ms in a file of 10,000 lines. See docs/files.md, which also says what Herdr 0.9.5 passes on to a program.

- The path of the file at the top of the code viewer, the folder view, and the Markdown reader, as the breadcrumbs of VS Code: `src › app › models › user.py`, with the folders dim, the file name bright, and its file icon. The path starts at the root of the git repository, or at the folder of the pane when there is no repository. When it does not fit, the folders in the middle shrink to `…` first. The viewer also shows the state of the file at the right end (`changed`, `new`, `staged`, and `reloaded` after a change on disk), with the colors of the project tree. A click on a folder of the path shows that folder in the folder view. The row costs about 0.1 ms in the first frame and starts no git command. `hopen --breadcrumbs off` (or the palette action "Layout: Show or hide the path at the top of the viewer, the folder view, and the reader") gives the line back. See docs/files.md.

- The code viewer, the folder view, and the Markdown reader scroll 3 lines past the end of the file, so that the last line does not sit on the status line. The rows under it are empty. `hopen --scroll-past N` (0 to 20, `0` turns it off), `HOPEN_SCROLL_PAST`, and the palette action "Layout: Choose how many lines the viewer scrolls past the end of the file" change the number. A file that is shorter than the screen does not scroll.

## [0.32.0] - 2026-12-09

### Added

- Copy from the code viewer and the project tree. In the viewer, `yp` copies the absolute path of the file, `yP` the path relative to the folder of the viewer, `yl` the path and line (`path:line`) of the chosen line, `yL` the same with the relative path, and `yy` the text of the line. `v` starts a selection of lines from the chosen line, the movement keys change its end, `y` copies the selected text, and `l` or `L` copy `path:first-last`. In the project tree, `yp` copies the absolute path of the row and `yP` the path from the top of the tree. Every copy writes the OSC 52 escape, so it reaches the clipboard of your own computer over SSH, and on the computer that you sit at it also runs `pbcopy`, `wl-copy`, `xclip`, or `xsel`. See docs/files.md.
- Icons for workspaces, as VS Code shows them. A workspace that `hopen` opens gets an icon before its name in the Herdr sidebar: one icon for a project of a `herdspace.toml`, one for a project of a VS Code workspace file, and one for a single folder. A project can set its own icon with `icon = "..."` in `herdspace.toml`, or with `"hopen.icon": { "name": "..." }` in a `.code-workspace` file, and `"none"` shows the name only. `hopen --list`, the palette, the list menu, and the picker of `hopen --open` show the same icons. The icons follow `hopen --icons`, and `hopen --convert` keeps them.
- `hopen --open` opens a file, a folder, or a workspace from one picker, as File > Open, Open Folder, Open Workspace from File, and Open Recent of VS Code. In Herdr, press `Cmd+O` on a Mac, or `Alt+Space`, then `Shift+O` (the key `Ctrl+Shift+O` stays with quick open for folders and the split of Ghostty on Linux). The palette has the action "Projects: Open a file, a folder, or a workspace". The picker starts in the folder of the pane and lists the folders first, then the files, with their icons. Typing filters the list, `Enter` goes into a folder or opens a file, `Tab` opens the folder under the cursor, `Backspace` on an empty filter goes up, and a path that you type and end with `/` goes there. A file opens as quick open opens it. A folder opens as a workspace with the project tree on the left, or focuses the workspace that has it already. A `herdspace.toml` or `.code-workspace` file opens its session with all its projects: the projects join the session of the pane when the list names it, and a list of another session starts in the background and shows how to see it. The group Recent at the top lists the last folders and workspaces. The picker draws its first frame from the first 400 entries and reads a large folder to its end in the background: 1.3 ms to the first frame and 22 ms from the start of the process to the first frame for a folder of 5,000 entries, and a key of the filter takes 2 ms there. See [Open a file, a folder, or a workspace](docs/hopen.md#open-a-file-a-folder-or-a-workspace).
- `hopen --edit [FILE[:LINE]]` opens a file in your editor at the line. With no file, it lists the files of the folder first. The palette action "Files: Edit a file in your editor" does the same. The editor is `HOPEN_EDITOR` (for herdspace only), then the editor that `herdspace editor COMMAND` saved, then `$VISUAL`, then `$EDITOR`, then `nano`, or `vi` when there is no `nano`. `nvim`, `vim`, `vi`, and `nano` get `+LINE`, `hx` and `micro` get `FILE:LINE`, and `code` gets `--goto FILE:LINE`.
- `herdspace editor COMMAND` chooses the editor of herdspace only, with no change to `$EDITOR` of your shell. `herdspace editor` shows the editor and where it comes from, and `herdspace editor default` forgets the choice. The palette action "herdspace: Choose the editor that herdspace opens for editing" lists the editors on the machine.
- `herdspace remove neovim` removes the Neovim that an older herdspace installed. See Removed.
- Search in the code viewer. `/` searches forward and `?` searches back, `n` and `N` go to the next and the previous match in the direction of the search, and an empty answer repeats the last search. The matches show while you type, the current match is bold and underlined, the status line shows the number of the match and the count (`[3/17] /text`), and a search goes round the end of the file. `:` and `Ctrl+G` go to a line, with `$` for the last line and `+20` and `-20` from the chosen line. The search keeps one joined copy of the text, so in a file of 100,000 lines each letter that you type takes 1 to 4 ms (it was 6 to 20 ms), and `n` takes no measurable time (it was up to 8 ms).
- `Enter` on a file in the project tree shows the file in one reused viewer pane, as the preview tab of VS Code does, instead of a new pane for each file. The first `Enter` opens the viewer, and each later `Enter` replaces its file, with no new process: the next file shows in about 2 ms. `p` in the tree, or `p` in the viewer, keeps a file in its own pane, and the next `Enter` opens a new viewer. After you close the viewer, the next `Enter` opens a new one. `hopen --view FILE --preview` starts a viewer that the tree can reuse. A Neovim in the tab, a Markdown file, and `o` keep their rules.

### Changed

- Each way to read a file opens the viewer: quick open, the palette, the project tree, `hopen --find`, `hopen --grep`, and the links of the Markdown reader (a file of code opens in the viewer, a Markdown file in the reader). `Ctrl+E` in quick open, `e` in the viewer, the folder list, and the reader, and the palette action "Files: Edit a file in your editor" open your editor. A Neovim or Vim that already runs in the focused pane still gets the file.
- The `code` and `review` templates start the folder view of the viewer (`hopen --view .`) in place of Neovim. A template that you changed or added stays as it is.
- `herdspace editor reader` and `herdspace editor normal` work only while the Neovim of an older herdspace is installed.
- In the code viewer, `?` is now the search back. The viewer shows its keys with `F1` or `g?`. The project tree also shows its keys with `F1` and `g?`, and keeps `?`.
- The viewer sees a change of its file sooner and keeps your place. It looks four times a second instead of once (one `stat` call, about 0.001 ms), also sees a file that was replaced by a rename, and waits until a burst of writes has stopped (at most one second) before it loads the file once. It keeps the scroll place and the chosen line when the file still has them, and the status line says which lines changed (`Changed on disk: lines 40-52`) while git gives the marks again. A deleted file keeps its last text on the screen, with a message.
- The docs explain why a popup in one window blocks the popup keys in the other windows of the same Herdr session, and how to avoid it. Herdr 0.9.5 has one popup for a session, takes the keys of every window into it, and runs no key of the configuration while a popup is open, so a key that asks "close it and open here" cannot work. The [hopen guide](docs/hopen.md#one-popup-for-the-whole-session) states the limit, and the [sessions guide](docs/sessions.md#one-session-for-each-window) shows how to give each window its own session.

### Deprecated

- `HOPEN_CODE=editor` still opens each file of code in your editor, as in the releases before. The viewer is the default now, so the variable has no use, and it goes in a later release.

### Removed

- herdspace no longer installs Neovim, LazyVim, its plugins, the language tools of Mason, the parsers of Tree-sitter, or the herdspace Neovim configuration. The setup is shorter and faster, and the viewer reads each file. The update from an older release removes what that release installed, and says so first: the Neovim program, `~/.config/herdspace-nvim`, and its plugins, tools, parsers, and caches, each checked against the checksums that the setup recorded. A configuration file that you changed gets a backup first, and the summary names it. A Neovim of yours (Homebrew or `apt`, from before the setup) and your own `~/.config/nvim` stay. `--keep-neovim` (and `--keep-existing`) keeps the old Neovim, `herdspace remove neovim` removes it later, and `herdspace uninstall` still removes it. `--skip-nvim-tools` is accepted and ignored.

### Fixed

- The setup no longer leaves the Auto Title plugin of Herdr running after it stops its own Herdr server. Herdr starts a plugin once and does not stop it with the server, and Auto Title leaves only when a new server takes over the same socket, so each stopped server left one `herdr-auto-title` process (the macOS test runs left dozens). The setup now stops the plugin programs of that server only, found by the plugin folder next to its socket and the socket in their environment, so the plugins of another session of the same home keep running.
- The viewer no longer loads `threading` at start on Python 3.12. The loader of `hopen` used `importlib.util`, which imports `threading` there. It now uses `importlib.machinery`, so the viewer starts a little faster, and the unit test `test_the_viewer_loads_only_its_modules` passes in a clean `ubuntu:24.04` container.

## [0.31.0] - 2026-12-08

### Added

- The code viewer, the folder list, the project tree, the Markdown reader, and the menus of `hopen` follow the theme of Herdr. Each built-in theme has its own palette: the text, the selected row, the colors of git, the colors of the file icons, and the syntax colors of the public palette of the theme (Catppuccin, Tokyo Night, Gruvbox, One, Solarized, Nord, Kanagawa, Rosé Pine, and Vesper, with their light themes). A test checks the contrast of each pair of each theme. When the theme changes, or, with `auto`, when the computer changes between the light and the dark mode, an open viewer, list, tree, or reader draws again with the new palette. A new setting, `hopen --theme herdr|NAME` (the file `~/.config/hopen/theme`, or `HOPEN_THEME`), picks a theme that is not the theme of Herdr, and the palette action "Layout: Choose the colors of the viewer, the folder view, the tree, and the reader" lists the themes with a sample. Dracula and Catppuccin Latte keep their colors.
- File and folder icons in the project tree, the folder list of the viewer (`hopen --view FOLDER`), and quick open (`hopen --quick-open`, `hopen --quick-folder`, and `hopen --find`), as in Neovim file trees and VS Code. A folder gets a closed or an open folder icon, and `.git`, `.github`, `node_modules`, `src`, `tests`, and `docs` get their own. A file gets its icon from its name (`Dockerfile`, `package.json`, `README.md`, `.gitignore`) and then from its extension, in a color of the palette of the light or dark mode. The icons are Nerd Font glyphs, which Ghostty draws with no patched font. They show in Ghostty and in a Herdr pane, and stay off in a terminal that is not known. `hopen --icons on|off|auto` and the palette action "Layout: Show or hide the file icons" change the setting. The lookup is a dictionary lookup, so the first frame of the tree and the folder list takes no more time.
- A read-only project tree in a pane beside the agent. `hopen --tree` (the key `Cmd+B` on a Mac, `Ctrl+Shift+B` on Linux, or the prefix, then `E`, and the palette action "Layout: Show, focus, or hide the project tree on the left") opens the tree on the left of the current pane, focuses a tree that shows, and closes a tree that has the focus. The tree shows the git repository of the pane. Each file and folder has the color and the letter of its git status (added, changed, new, deleted, conflict, ignored), and a changed file shows its added and removed lines. `b` shows only the files that the branch changed against the default branch. `Enter` opens a file in the code viewer in a pane next to the tree, `o` asks where, and `d` shows the git diff of the file. The tree draws at once, reads only the folders that you open, runs git in the background, and refreshes once after a burst of changes. `hopen --tree-here` shows the tree in the current terminal. See [The project tree](docs/files.md#the-project-tree).

### Changed

- The pinned tools move to newer releases: delta 0.23.0, Node.js 24.23.0 (the Node.js that herdspace downloads on Linux for mermaid-cli), the herdr-auto-title plugin 0.26.0, and the Oh My Zsh commit of the shell. The Neovim plugin lock moves gitsigns.nvim, nvim-lspconfig, nvim-treesitter, render-markdown.nvim, SchemaStore.nvim, and tokyonight.nvim to newer commits. None of the release notes lists a breaking change that herdspace uses.

### Fixed

- The setup and `herdspace add mermaid-cli` no longer print `[ok]` when the download of Chromium for the diagrams fails. npm still succeeds in that case, and `mmdc` fails later, when the viewer or the Markdown reader draws a diagram. After the install, herdspace now draws a one-line diagram to a temporary file. If that fails, it prints a warning with the command to try again (`herdspace add mermaid-cli`), installs nothing, and shows the step as failed in the summary. The rest of the setup goes on.
- The install of mermaid-cli no longer prints a deprecation warning for KaTeX. The lockfile of mermaid-cli forced KaTeX 0.18.11, which its authors marked as deprecated, because they published it with breaking changes. It now forces KaTeX 0.19.1, which has the same security fixes. Diagrams with math still draw.

## [0.30.1] - 2026-12-07

### Fixed

- The setup no longer waits forever when Neovim cannot download its plugin manager, lazy.nvim, for example with no network. Neovim waited for a key press that a setup with no screen never sends. Each try of the plugin step now stops after 10 minutes. A failed download prints a warning with the command to try again, and the summary says "failed", not "done". The step also checks that lazy.nvim loads, so a half download from a stopped setup counts as missing. Neovim now downloads lazy.nvim again when its folder exists but has no files, which a stopped setup can leave.
- On macOS, a Ctrl-C at the moment when the setup wrote a file could leave a copy of that file, for example `init.lua`, in the folder where you ran the setup. bash still ran the copy after the Ctrl-C stopped the part that names its temporary file, and macOS `cp` with an empty name copies into the current folder. The setup now names its temporary files with no subshell. In the same way, `herdspace remove` no longer takes a folder name from a part that a Ctrl-C can stop, so a Ctrl-C there cannot remove the whole `~/.local/bin` folder.
- A setup that stopped in the middle of a git download, for example of Oh My Zsh, could leave a git lock file such as `~/.oh-my-zsh/.git/index.lock`. The next run, which cleans up after the stopped setup, then stopped with `Unable to create '.../index.lock': File exists`. The next run now removes the lock files of the repositories that the setup pins, only after a stopped setup.
- The setup no longer stops with no message when Homebrew or apt cannot list its packages at the start, for example `brew list --cask` with an error. The record of the first setup then says that the package list is unknown, and no package counts as added, so `herdspace uninstall` never offers to remove a package that was there before the setup.
- On macOS with the bash that macOS ships (bash 3.2), `herdspace uninstall` after a stopped setup now removes the temporary files of that setup. Before, it printed `ambiguous redirect` and `command not found`, and left files such as `~/.config/herdspace/.extras.zsh.hs-tmp.<number>`.
- On macOS, the setup prints paths in the home folder as `~/...` again. The bash of macOS (bash 3.2) printed `\~/...`, so a command in a message, for example the undo command after a Ctrl-C or the command that puts a backup back, did not run when you copied it.

## [0.30.0] - 2026-12-07

### Added

- `herdspace uninstall` puts the machine back in the state that it had before the first setup. The first setup records the login shell and the installed packages in `~/.local/share/herdspace/before`, and each file or folder of yours that it replaces, with its backup. The uninstall puts back each replaced file or folder from its backup (when you did not change the herdspace copy), sets the login shell back on Linux (when the setup changed it and it is still zsh), and lists the Homebrew and apt packages that the setup added. It removes those packages only when you answer yes, or with the new `--remove-packages`. A package from before the setup never goes. `herdspace uninstall --check` shows all of it first. A setup from an older release has no record, so its uninstall works as before, and says so.

### Changed

- `--yes` (and the new short form `-y`) now answers every question of the setup, not only the prerequisites. A changed file gets the herdspace version after a backup, as with `--replace-all`. Your own `~/.zshrc` gets only the block of the shell extras, your own `~/.config/nvim` stays, the keys are the herdspace keys, no optional tool is added, and no export moves from your bash files. `--keep-existing` still wins for the files. The summary at the end lists each answer that `--yes` gave. It works with `bootstrap.sh` and `herdspace update --yes`. `herdspace uninstall --yes` still keeps the packages that the setup added, unless you also add `--remove-packages`. A password for `sudo` is still asked for.

### Fixed

- On macOS, the setup no longer fails at "Python 3.11 or later for hopen" when an older `python3` comes first on PATH, for example from pyenv, conda, or the python.org installer. The check looks for any Python 3.11 or later: on PATH under each name, and then in the Homebrew folders, so it finds the Python that `brew install python` just installed. If the install really fails, the message says why, and it no longer tells you to run the command that just failed. The setup saves the Python that it found in `~/.local/share/herdspace/python`, and `hopen` starts that Python, so an older `python3` first on PATH does not run `hopen` either. The real program behind a pyenv shim is saved, because a shim can start another Python in each folder.
- A setup that stops before its end (Ctrl-C, a lost connection, a kill, or an error) no longer leaves a half-written file. Each file, the manifest, and each program goes in place with one rename. The setup writes a marker at its start and removes it at its end. When a setup stops, it says how to finish or undo it, the next run says that the last setup stopped and cleans up after it, and `--check` lists it. On Linux, the next run waits for an `apt-get` that still runs, and first finishes a package install that stopped in the middle. `herdspace uninstall` works after a stopped setup, and removes its temporary files.

### Security

- mermaid-cli moves to Puppeteer 25, which no longer uses `extract-zip`. That package had two security alerts with no fix (GHSA-jmr9-qjv8-65gv and GHSA-7pqw-9j4j-h8q3): an archive with symlinks could write outside its folder when Puppeteer unpacked Chromium. Puppeteer 25 needs Node.js 22.12 or later. On Linux with an older Node.js, such as Node.js 18 on Debian 12 and Ubuntu 24.04, `herdspace add mermaid-cli` downloads a pinned Node.js from nodejs.org to `~/.local/share/herdspace/node`, checks it against its checksum, and runs mermaid-cli with it. The Node.js of the system stays as it is. `herdspace update` installs the new version when mermaid-cli is added. `herdspace remove mermaid-cli` removes that Node.js too.

## [0.29.0] - 2026-12-04

### Added

- `hopen --view FILE` shows a file of code with syntax colors, line numbers, and the git changes of the file: marks for added, changed, and removed lines, `]` and `[` to go to the next and the previous change, and `c` to show the changes since the last commit or only the changes that are not staged. It never changes the file, and `e` opens the editor at the chosen line. It opens a file of 10,000 lines in about 30 ms, with the start of Python, and draws each frame of a scroll in well under a millisecond. When the file or the git index changes, it shows the new text and marks. `FILE:N` or `--line N` opens it at a line, and `--search TEXT` marks the matches. It knows about 25 languages, and uses the colors of `bat` for others. See [View a file of code](https://github.com/MussaCharles/herdspace/blob/main/docs/files.md#view-a-file-of-code).

- `hopen --view FOLDER` lists the files and folders of a folder, with their git changes: a mark for a changed or a new file, and for a folder with changes inside. `Enter` shows a file in the viewer, and `q` or `Backspace` there comes back to the list at the same place. `Enter` on a folder goes into it, and `h`, `Backspace`, or `-` goes up. The entries that `.gitignore` names are hidden, and `i` shows them. The list reads only one level of the folder, and git runs in the background, so a folder of 5,000 entries shows in about 5 ms. The palette has the action "Files: View the files of this folder, with their git changes".

### Changed

- Quick open for folders (`Cmd+Shift+O`) shows the chosen folder in the folder list of the viewer by default: the menu after `Enter` offers the viewer in the current shell, in a new pane on any side, or in a new tab, and then the shell choices of before. The choice of the last time comes first. `Ctrl+V`, `Alt+V`, `Ctrl+S`, `Alt+S`, and `Ctrl+T` still open a shell there with no menu.
- Quick open (`Cmd+P`) and the search of the palette open a file of code in the new viewer when no Neovim runs in the focused pane or in the tab: in the focused shell at its prompt, or in a split on the right. `Ctrl+V`, `Alt+V`, `Ctrl+S`, `Alt+S`, and `Ctrl+T` open the viewer on a side or in a new tab. In the viewer, `e` opens the editor at the line. A running Neovim still gets the file. `Ctrl+E` opens Neovim, and `export HOPEN_CODE=editor` keeps Neovim for all files of code. The palette has the action "Files: View a file of code, with its git changes".
- Each `hopen` command starts faster. Python keeps the compiled modules of hopen in `~/.cache/herdspace/pycache` and does not compile them again at each start, and `bin/hopen` no longer starts Python once only to ask its version. The installed folder still gets no `__pycache__` folder.

- The palette actions that opened a new tab now ask where they open: a new pane on the right, on the left, below, or above the current pane, or a new tab. These are "Files: Open this folder in the editor", "Files: Read a Markdown file, rendered" (also in the popup), "Git: Open lazygit in a new pane or tab", "Agents: Start an agent", and the herdspace actions `update` and `keys`. The place of the last time comes first, so a person who works in panes chooses once and then presses Enter.
- `Alt+V` and `Alt+S` open a file, a folder, or a program on the left or above, next to `Ctrl+V` (right), `Ctrl+S` (below), and `Ctrl+T` (tab). They work in the palette, quick open, quick open for folders, and the search.

## [0.28.0] - 2026-12-04

### Added

- `hopen --quick-folder` is quick open for folders: choose a folder of the project, and go there in the current shell, or open a shell there in a new pane on the right, on the left, below, or above, or in a new tab. In Herdr, press `Cmd+Shift+O` on a Mac, `Ctrl+Shift+O` on Linux, or the prefix, then `Shift+F`. The palette has the action "Files: Go to a folder of the project, or open a shell there". On Linux, `Ctrl+Alt+Shift+O` keeps the Ghostty split of `Ctrl+Shift+O`.
- `hopen --terminal` shows or hides a terminal below the editor, like `Cmd+J` in VS Code. In Herdr, press `Cmd+J` on a Mac, `Ctrl+Shift+J` on Linux, or the prefix, then `T`. The first press splits the current pane down in its folder. The next press moves the terminal to its own tab, with the label `terminal`, and its shell keeps running. The press after that brings it back below the same pane, with the same height. The other panes of the tab keep their places. The command palette has the action "Show or hide the terminal below". On Linux, `Ctrl+Alt+Shift+J` keeps the Ghostty action of `Ctrl+Shift+J`.
- The command palette asks where a live program opens: btop, the live GPU view, ncdu, lazydocker, and the logs of a container. Choose the popup, a new pane on the right, on the left, below, or above the current pane, or a new tab. The place that you chose last time for that program comes first, so Enter keeps it. `Ctrl+V`, `Ctrl+S`, and `Ctrl+T` in the palette still open the program on the right, below, or in a new tab, with no question.

### Fixed

- The palette action "System: Watch the GPU live" closes with `q` or `Esc`, and its first line names the keys. Before, it ran `watch -n 1 nvidia-smi`, which stops only with `Ctrl+C`, so the popup looked stuck.

## [0.27.1] - 2026-12-03

### Fixed

- The Mermaid diagrams of `hopen --read` follow `herdspace mode`. Before, the reader always drew them with the dark theme of Mermaid, which is hard to read on a light theme. The light mode now uses the default theme of Mermaid, and the auto mode draws a white card that reads on both kinds of theme.

## [0.27.0] - 2026-12-03

### Added

- The links of `hopen --read` open: a click, or `o` and the letter on a link. A link to a Markdown file opens it in the reader, at its heading if the link names one. A heading link goes to the heading, and a link to another file opens in the editor. A web link opens in the browser on your computer, and over SSH the reader copies it to your clipboard. `Alt+Left` (or `Backspace`) and `Alt+Right` go back and forward, as `‹` and `›` on the status line and the side buttons of a mouse do.
- `+` and `-` in `hopen --read` make the images and the Mermaid diagrams bigger or smaller, in steps from 50% to 400%. At a large size, a tall diagram is taller than the screen, and the scroll moves through it. The reader keeps the size for all files.

### Fixed

- A scroll through images in `hopen --read` on Linux sends about five times less data. Herdr sends each image to the terminal as raw pixels, and on Linux the reader sent each image at full size, because it made its smaller copy only with the `magick` command of ImageMagick 7. The reader now also uses `convert` of ImageMagick 6, and the Linux server setup installs the `imagemagick` package when neither command exists. JPEG, GIF, and WebP images now show on such a server too.

## [0.26.1] - 2026-12-03

### Added

- The palette has "Change the text size" in the Layout group. On the Mac that shows Ghostty 1.3 or later, it makes the text bigger, smaller, or the default size, until Esc. Over SSH, it shows the keys of Ghostty: `Cmd+=`, `Cmd+-`, and `Cmd+0` (Ctrl on Linux). "Help: the keys" lists them too. See docs/layout.md.

### Fixed

- On Ubuntu, the setup and `herdspace add mermaid-cli` no longer stop at the screen of needrestart ("Pending kernel upgrade"), and they print no list of services to restart. Each apt command of herdspace runs with `NEEDRESTART_SUSPEND=1`, for that command only. herdspace restarted no service before either, and the settings of the system stay as they are.

## [0.26.0] - 2026-12-03

### Added

- `herdspace mode auto|light|dark` chooses the light or dark mode of Herdr. `auto` follows the light or dark mode of the computer that you type on, with Herdr's own `auto_switch`. Each mode has its own theme: `herdspace theme` with a light theme sets the theme of the light mode. The menus of `hopen`, the results of the palette, the reader, and `herdspace` get colors for each mode, with enough contrast on light themes. The palette has "Change the light or dark mode" in the herdspace group. See docs/look.md.

### Changed

- The mouse wheel in `hopen --read` moves the text in even steps at 60 frames each second: large steps first, then smaller steps until it stops. While the text moves, a frame sends at most one new image, so that a large image does not hold up the scroll.
- The pinned tools: git-delta 0.22.0, Auto Title 0.25.0, Oh My Zsh, and 13 Neovim plugins of the lock file, each at the newest release or commit that is at least 7 days old. A new setup uses the new plugin lock file. An existing Neovim keeps its own, because Neovim changes the file.

### Fixed

- Neovim no longer stops at "Press ENTER or type command to continue" on its first start on a slow machine. The first start printed many messages at once, for example the downloads of the parsers and an error of markdownlint-cli2 before the setup installed it. Now each message shows for 3 seconds, and the linter runs markdownlint-cli2 only when it is installed.
- Oh My Zsh no longer asks to update when a shell starts. Newer Oh My Zsh reads the update mode from a zstyle first, so the herdspace shell now sets `zstyle ':omz:update' mode disabled`, also when `~/.zshrc` set another mode before it. herdspace pins Oh My Zsh, and a herdspace release brings its updates. The weekly check of the pins now counts a shell pin as old when its commit is more than 30 days old.

### Security

- mermaid-cli takes the fixed versions of basic-ftp (6.2.6), zod (4.6.7), and KaTeX (0.18.11), which had security alerts. herdspace stays on Puppeteer 24 and mermaid-cli 11, because the newer majors need Node.js 22 and Debian 12 and Ubuntu 24.04 have Node.js 18. `herdspace update` installs the new lockfile when mermaid-cli is added.

## [0.25.1] - 2026-12-02

### Added

- The palette has "Close the pane" in the Workspace and tabs group. It asks first, and the default answer is no. The key is the prefix, then `X`.

### Fixed

- `herdspace update` asks about the optional tools again for each new release. Before, the setup saved the answers with no release, so after the first questions it never asked again, and an update did not offer mermaid-cli.

## [0.25.0] - 2026-12-01

### Added

- `herdspace add mermaid-cli` installs mermaid-cli, so that the reader draws Mermaid diagrams. The setup asks about it, as it does about the other optional tools, and the default answer is no. `npm ci` installs the versions of a lockfile in herdspace, with a check of each package against its checksum. The install takes about 800 MB with Chromium. On Linux, herdspace asks before it installs the packages that Chromium needs with `apt-get`. See docs/setup.md.
- `hopen --read` shows a Mermaid diagram as a picture when mermaid-cli (`mmdc`) is installed. Without it, the reader shows the source of the diagram and a note.
- The arrow `«` at the bottom of the contents of the reader hides them, and `»` at the bottom left shows them again, as in the sidebar of Herdr.
- `h` moves the focus of the reader to the contents, and `j` and `k` then move through the headings. The text follows the chosen heading. A click on a heading also moves the focus to the contents.

### Changed

- The reader loads the images ahead of the scroll, in a background thread, so that a scroll never waits for a large file. A large image goes to the terminal as a smaller copy. An image that is still loading shows its name.

### Fixed

- Parts of an image in the reader no longer go blank in a fast scroll. Each cell of an image now names its row and its column, so that a partial redraw of Herdr keeps its place.

## [0.24.1] - 2026-12-01

### Added

- `hopen --read` keeps the place where you stopped in each file, and opens the file there the next time. `--line N` starts at the heading of line N of the file, and `--search TEXT` marks each match.
- `<` and `>` make the contents of the reader narrower or wider, and you can also drag the line beside them with the mouse. The reader keeps this width for all files. `w` shows the text at most 100 cells wide.

### Changed

- A Markdown file opens in the reader of `hopen --read`, not in Neovim: in quick open, the search of the palette, `ff`, and `fif`. A search result starts the reader at its heading, with each match marked. `Ctrl+E` in place of Enter opens the file in the editor, and `HOPEN_MARKDOWN=editor` keeps the editor for all Markdown files. See [Read a Markdown file](docs/files.md#read-a-markdown-file).
- The text of the reader fills the width of the window. Before, it stopped at 100 cells, and a wide window had an empty part on the right.
- The contents of the reader have a title with the count of the headings, a bar at the current heading, and an ellipsis at the end of a heading that does not fit.

## [0.24.0] - 2026-12-01

### Added

- `hopen --read FILE` shows a Markdown file, rendered, in the terminal: colored headings, lists, tables, code blocks, quotes, and links, a table of contents on the left, search, and the images of the file. A row of images in an HTML table shows side by side, as on GitHub. The reader sends each image to the terminal once, with the Kitty graphics protocol, so that the scroll stays fast. It loads the file again when the file changes, and `e` opens the file in the editor. The palette action "Files: Read a Markdown file, rendered" now opens this reader in place of Neovim. See [Read a Markdown file](docs/files.md#read-a-markdown-file). The README and the files guide show screenshots of the reader.

### Changed

- Neovim no longer shows images in a Markdown file or an image file. The images made Neovim slow to open and to scroll a Markdown file.

### Fixed

- The setup and `herdspace add` try a download 4 times. Before, a short error of GitHub, such as the code 618, stopped the setup, because `curl --retry` does not retry such a code.
- The layout guide says how the swap keys of the panes work: the focus moves with the pane, each swap needs the prefix again, and a swap at the edge does nothing. A new test presses the swap keys in a real Herdr client, in the legacy keys and in the kitty keyboard protocol.

## [0.23.1] - 2026-11-30

### Changed

- The README shows a grid of 16 screenshots, with the Docker and System groups, lazydocker, btop, and ncdu. The guides show the new screenshots, and the cheat sheet names the views of Docker and of the machine.

### Fixed

- `hopen --ports` and the ports view of the palette have a title and the indent of the other views, and each column is as wide as its longest value. Before, the wide columns broke the lines in the popup.

## [0.23.0] - 2026-11-30

### Added

- The results of the palette use color for meaning: titles in purple, names in cyan, good states in green, warnings in yellow, problems in red, and secondary text dim. For example: the use of a disk, the state of a container, the load, the available memory, failed services, the errors of the system log, the ports, and `herdspace add` and `herdspace --version`. The tables keep their widths. With `NO_COLOR=1`, or when the output goes to a file or a pipe, the results have no color.

## [0.22.1] - 2026-11-30

### Fixed

- Each update to a new version asks about the optional tools that are not installed, such as the new ncdu. The default answer is no, and a second setup of the same version asks nothing. Before, the setup asked only one time, so an update from 0.20.0 or 0.21.0 did not offer ncdu.
- The palette opens an ncdu older than 2.5, such as ncdu 1.18 of Debian 12. Before, it stopped with `Unknown option '-t'`. The setup, `herdspace add`, and "Add a tool" in the palette now offer a new ncdu in `~/.local/bin` for you only, and the old ncdu stays.

## [0.22.0] - 2026-11-30

### Added

- ncdu is a third optional tool: `herdspace add ncdu`. The System group of the palette explores the disk use with it, read-only, in the current folder, your home folder, or the whole disk, from big to small. "Free space here" opens ncdu with its delete key, which asks before each delete. On Linux, ncdu 2.9.1 is pinned with a checksum.
- Docker: "Clean all of the build cache" runs `docker builder prune --all`, after a question. It frees more space than the build cache cleanup, and the next builds take longer. It removes no image, container, or volume.

### Fixed

- The `hopen` release archive holds only the files that git tracks. The archive of 0.21.0 also held `__pycache__` folders from a local Python run. They do no harm, because Python ignores bytecode of another version or of changed sources.

## [0.21.0] - 2026-11-30

### Fixed

- The palette runs the logs of a container, lazydocker, btop, and the live GPU view in its popup, so that they change only the window where the palette opened. Before, a new tab moved each window of the same session, because Herdr has one focus for all of them. `Ctrl+V`, `Ctrl+S`, and `Ctrl+T` still open them in a pane or a tab.

### Added

- New palette actions for daily use. Docker: clean the build cache, and remove the untagged images. Each cleanup shows the disk use, asks first, and never removes a container or a volume. System: the largest folders and files of the current folder, the IP addresses, the recent logins, the system and kernel version, and on Linux with systemd the failed services and the recent errors of the system log. With `nvidia-smi`, "Watch the GPU live" opens a pane that shows the GPU each second.

### Changed

- When a palette action shows a result in the popup, Esc goes back to the palette, and Enter closes the popup as before. A slow view, for example of Docker or the disks, shows a spinner until its result is ready.

## [0.20.0] - 2026-11-30

### Added

- The command palette has a Docker group, when `docker` is installed: the services of the Compose project of the folder, the containers, the logs of a container, the networks with their containers, the disk use, the images, and the volumes. Each action only reads. See [Docker](docs/hopen.md#docker).
- The command palette has a System group: the disk space, the memory use, the CPU load and the top processes, the logged-in users, and the uptime, with the command of Linux or macOS. It shows the GPU use when `nvidia-smi` is installed, and it opens btop when `btop` is installed. Each action only reads. See [System](docs/hopen.md#system).
- Optional tools: lazydocker and btop. The first server setup at a terminal offers them, and the default answer is no. `herdspace add NAME` adds one later, and `herdspace remove NAME` removes it. On Linux each tool has a pinned version and a checksum. The palette opens lazydocker from the Docker group and btop from the System group, and the herdspace group can add and remove them. `herdspace uninstall` removes the tools that herdspace added. See [Optional tools](docs/setup.md#optional-tools).

## [0.19.1] - 2026-11-29

### Changed

- herdspace describes itself as the human side of Herdr: "Stay in the loop with your coding agents: open, find, read, and review, from one terminal." The README tiles use these four groups.
- The README starts with what you get: a short video of the command palette, quick open, and the go-to picker, and screenshots of the palette, quick open, templates, and Neovim with lazygit. The guides of the palette, quick open, and the search have screenshots too.

### Fixed

- The command palette shows each action one time. A recently used action moved to the top as a copy, so a search showed it two times.
- The letters that match a search in the palette and the other popups are white, bold, and underlined. They used the pink of the "Agents" group, so they did not stand out in some rows.

## [0.19.0] - 2026-11-29

### Changed

- The client setup needs no server any more, and it does not connect to one. It does not check the SSH connection, and it does not copy the Ghostty terminal description to a server: an `ssh` that you type in Ghostty sends the terminal type `xterm-256color`, which each server knows. The quick start is now `bash -s -- client`.
- `--server NAME` is not needed. The setup accepts it, prints one note, and ignores it. `herdspace update` drops it from the saved setup, so an older client setup updates with no question.

### Added

- The SSH guide (`docs/ssh.md`) explains how to work with many servers: `ssh` to each server, or `herdr --remote NAME --session LIST --remote-keybindings server` with Herdr on the client, and `herdr machine add`. The palette and the prefix work with `--remote` only with the keys of the server.

## [0.18.0] - 2026-11-28

### Added

- `herdspace prefix [KEY|default]` shows or changes the prefix key of Herdr. Herdr checks the key first, and each running session reloads its configuration, so the new key works at once. The choice is in `~/.config/herdspace/prefix`, and an update keeps it.
- `herdspace theme [NAME|random|default]` and `herdspace color [NAME|#rrggbb|random|default]` change the theme of Herdr and its accent color, the color of the headers and the highlights. `random` chooses one for you. An update keeps the choices. The guide is `docs/look.md`.
- The command palette has "herdspace: Change the Herdr theme" and "herdspace: Change the Herdr accent color", with a color sample for each entry and "Random" first.
- The command palette has "herdspace: Change the Herdr prefix key". The right side of the row shows the current prefix. The list offers `Alt+Space`, `Ctrl+A`, `Ctrl+S`, `Ctrl+B`, and a key that you type.

### Changed

- The prefix key of Herdr is now `Alt+Space` (`Option+Space` on a Mac) in place of `Ctrl+B`. One hand presses both keys, and the shell, Neovim, lazygit, and the agents do not use it. Herdr cannot pass the prefix on to a pane, so a prefix takes its key from every program inside Herdr. An update changes it with no question. To keep `Ctrl+B`, run `herdspace prefix ctrl+b`. On Linux, GNOME and KDE use `Alt+Space` for the window menu: turn off that shortcut.
- The palette, its hints, and the messages of `hopen` show the current prefix in place of a fixed `Ctrl+B`.

## [0.17.1] - 2026-11-28

### Fixed

- `hopen --palette` and the other commands no longer stop with a Python traceback on a machine with no `git`, `fd`, `rg`, `fzf`, or `herdr`. A missing program is a failed command again, as in 0.16.0.

## [0.17.0] - 2026-11-28

### Changed

- Each release page lists the pull requests of the release below the changes, with the author of each and a link to the full comparison.
- `hopen` is now Python, with only the standard library, in place of bash. It needs Python 3.11 or later, as before, and the setup installs it. Each option, message, state file, and exit code stays the same. `bin/hopen` is a short bash file that starts it, and `~/.local/lib/hopen/` holds the Python package. An update removes the bash modules of the older `hopen`, if nobody changed them. The `herdspace` command and the setup stay in bash, because they must run on a client that has no Python.
- After `hopen --find`, `--quick-open`, or `--grep` opens a new split, `hopen` ends with exit status 0. Before, it went on past its last step, and could print an error in the popup.
- `hopen --palette --print` prints no empty line at the end.

## [0.16.0] - 2026-11-28

### Changed

- The `herdspace` command is split into modules in `lib/herdspace/`, one file for each command. The setup installs them to `~/.local/lib/herdspace/`, next to `~/.local/bin/herdspace`, and the uninstall removes them last. The behavior of the command does not change.
- The command palette of `hopen` is split into one file for each group, in `lib/hopen/palette/`. The setup and `install.sh` install the files to `~/.local/lib/hopen/palette/`, with the other modules. The palette does not change.

## [0.15.0] - 2026-11-28

### Changed

- `hopen` is split into modules in `lib/hopen/`, one file for each part, so that a change touches one small file. The setup and `install.sh` install the modules to `~/.local/lib/hopen/`, next to `~/.local/bin/hopen`, and the uninstall removes them. The behavior of `hopen` does not change.
- When you have your own `~/.config/nvim`, the server setup asks once: keep it, use the herdspace editor (your folder goes to a backup), or show the difference. A keep answer stays saved. With no terminal or with `--keep-existing`, the setup keeps the folder. `--replace-all` moves it to a backup.
- The palette, quick open, and the search look like the popups of Herdr: the colors of the Herdr theme and a rounded frame with a label. Each group of the palette has its own color, and quick open shows the folder of a file dim. `NO_COLOR=1` turns the colors off.
- The palette action "Files: Choose folders, and search them with the ignored files" opens a file or searches the text in the folders that you choose, with the files that `.gitignore` names. It skips `node_modules`, `.venv`, and other folders of dependencies. `hopen --find`, `--quick-open`, and `--grep` take `--with-ignored FOLDER` for the same search. `docs/files.md` names `H` in the file tree, which shows the ignored files.
- In Herdr or over SSH, a copy in the herdspace Neovim, for example `yy`, goes to the clipboard of the computer in front of you, with OSC 52. Before, the text stayed in Neovim.
- The palette has "herdspace: Show or change the editor mode" on a server. When your own `~/.config/nvim` stays, the server setup says that `nvim` starts it, and how to start the herdspace editor.
- The herdspace Neovim shows no warnings of linters and language servers, and no spell marks in Markdown and text files, because the files are for reading. `Space`, `u`, `d` shows the warnings, and `Space`, `u`, `s` the spell marks. Go to a definition and hover still work. `herdspace editor normal` keeps the defaults of LazyVim, and `herdspace editor reader` goes back.
- The README has a section "For coding agents" with the command that installs the herdspace skill, and `docs/agent-setup.md` explains `-g`, the update, and the Herdr skill. `tools/release.sh --preflight` names each skill with no change since the last tag, when the code changed.
- The herdspace skill for agents knows quick open, `Ctrl+Q`, the place keys and the integration actions of the palette, and the Herdr integrations of the server setup. It says that herdspace never installs an agent.
- `docs/setup.md` says plainly that the client setup installs no Herdr, that `--server` installs nothing on a server, and what `both` does, and the table of the parts has a Both column.

## [0.14.0] - 2026-11-27

### Changed

- Each action of the palette shows its key or its command at the right, with the direct key first, for example `Cmd+T, Ctrl+B C`. The header says how to open the palette, and that the `Cmd` keys are `Ctrl+Shift` on Linux.
- The palette shows the Herdr integrations, and adds or removes one for an agent. In Herdr, a result of "Files: Search in the files" opens like quick open, at its line, and "Files: Find a file, and open it" shows only outside Herdr, because quick open replaces it.
- Quick open opens the file in the focused pane when it is a shell at its prompt, and the shell comes back when Neovim closes. A new editor of quick open closes its split when Neovim closes, and the focus returns to the old pane.
- `Ctrl+Q` in Neovim closes the file, as `Cmd+W` in VS Code, and closes Neovim when no other file is open.
- The server setup adds the Herdr integration for each of the 18 agents that Herdr 0.9.5 supports, when the agent command is on the `PATH` and its folder exists. It looks for the same command names as Herdr, for example `cursor-agent`, not the `cursor` command of the Cursor editor. See [Agent programs and integrations](docs/agents.md#agent-programs-and-integrations).
- The README has a "Commands" section with the daily commands: the palette, quick open, `ff`, `fif`, tasks, ports, and the `herdspace` commands.
- The keys and commands have one page for each task: [move around](docs/navigation.md), [panes and layout](docs/layout.md) (with the swap keys `ctrl+b`, `shift+h` to `shift+l`), [files and the editor](docs/files.md), [git and worktrees](docs/git.md), [sessions](docs/sessions.md), and [agents](docs/agents.md). The cheat sheet keeps the daily commands and links each page. The README starts with the links to the docs and the quick start.

## [0.13.0] - 2026-11-26

### Added

- Quick open, like `Cmd+P` in VS Code: `Cmd+P` in Herdr (`Ctrl+B`, then `F` on Linux) lists the files of the project. The chosen file opens in the Neovim pane of the tab, or in a new split on the right, and gets the focus. See [Quick open](docs/hopen.md#quick-open).
- Neovim shows Markdown headings with an icon in place of `###`, and checkboxes as boxes. It shows images in a Markdown file and image files, with the Kitty graphics protocol, in Ghostty and in Herdr 0.9.2 and later. Without ImageMagick, it shows PNG files only.
- The palette action "Files: Read a Markdown file, rendered" opens a Markdown file of the folder read-only in the editor. See [Markdown](docs/files.md#read-a-markdown-file).

### Changed

- `docs/keyboard-shortcuts.md` links the keyboard docs of Herdr, and its new section "Move in the lists" gives the keys of the Goto picker (`j`, `k`, `/`) and of the herdspace lists (`Ctrl+N`, `Ctrl+P`).

### Fixed

- After `Ctrl+V` or `Ctrl+S` in the palette, the new pane gets the focus. Before, the focus stayed on the old pane.

## [0.12.2] - 2026-11-25

### Fixed

- `ls -ltr` and other commands with a flag that means something else in `eza` failed, for example with `invalid value 'rF' for '--time <FIELD>'`. `ls` and `ll` now run `eza` only with the flags `-l`, `-a`, `-A`, `-R`, `-F`, `-d`, `-1`, `-r`, and `-h`, and the standard `ls` with any other flag.

### Changed

- The install jobs of the Release check wait until the files of a new release download, so that they do not fail right after a publish. See `tools/wait-release-files.sh` and [docs/ci.md](docs/ci.md).

## [0.12.1] - 2026-11-25

### Fixed

- On Linux, the "System packages" step no longer fails with `held broken packages` when a tool comes from another source than apt, for example Node.js from NodeSource, where the `npm` package of the system conflicts with the `nodejs` package. If the commands of a package already work, the setup installs no package for them and names them. A package that is held with `apt-mark hold` now counts as installed.

## [0.12.0] - 2026-11-25

### Added

- In the command palette, `Ctrl+V`, `Ctrl+S`, and `Ctrl+T` open a program on the right of the current pane, below it, or in a new tab, instead of its usual place. This works for the editor, lazygit, find, search, tasks, agents, and worktrees. In the numbered menu, a word after the action does the same, for example `edit right`. See [Choose where a program opens](docs/hopen.md#choose-where-a-program-opens).

## [0.11.1] - 2026-11-25

### Changed

- The README and `docs/updating.md` say what an update changes in a running session: the new commands work at once, an open shell needs `exec zsh` for the shell changes, and a new Herdr version needs a restart of the session.

### Fixed

- `tools/known-hashes.sh` also lists a file version that only a merge commit made, for example the `bin/herdspace` of 0.11.0. A setup with no manifest now updates such a file with no question.
- `herdspace update` no longer prints `work: unbound variable` at the end, and it removes its download folder. The cleanup at exit used a local variable of the function.
- With zsh 5.8, for example on Ubuntu 22.04, each new shell printed `extras.zsh:unset:59: _hs_keys[^[c]: invalid parameter name`, and the rest of the shell extras did not load. The extras now save only the keys that have another widget, so they need no `unset` of one key.

## [0.11.0] - 2026-11-25

### Added

- Each release tag has an SSH signature, and `.github/release-signers` lists the release keys. `docs/setup.md` shows how to check a tag with `git tag -v`, and what the checksum, the attestation, and the signature each show.
- `herdspace update --version <tag>` installs one release, also an older one, with the saved role and options. It checks the tag, says when it goes back, and leaves out a saved option that the older release does not know. See [Go back to an older release](docs/updating.md#go-back-to-an-older-release).
- `docs/setup.md` lists the supported systems, and the network use of each part, in "Network use and privacy". herdspace sends no telemetry. `docs/updating.md` has the rules for old options, in "Old options and deprecation".
- `herdspace uninstall` removes what the setup wrote. `herdspace uninstall --check` lists the changes and changes nothing. The command asks once, and it needs `--yes` with no terminal. It removes each file that no person changed, the marked blocks of herdspace, the Herdr login service, and the data of herdspace. On a Mac, it gives the Ctrl arrow shortcuts back to Mission Control. It keeps each file that you changed, and it never removes a project, a Herdr session, Herdr, or a package.

### Fixed

- The move of exports from the bash files to `~/.zshenv` no longer fails when `~/.zshenv` already has a block from an earlier move. The test after the move starts from the environment that zsh has after the old block, and checks only the new lines. If the test fails, the message names the variables that differ, with no value.
- `bootstrap.sh` and `install.sh` keep all their code in a `main` function, and the last line calls it. If a download with `curl` stops in the middle, bash runs nothing.

## [0.10.0] - 2026-11-24

### Changed

- The command palette lists every action in groups, as in VS Code: Projects, Tasks, Files, Git, Agents, Layout, Workspace and tabs, Sessions, Network, herdspace, Herdr, and Help. Each action shows its key or command at the right. The last 5 actions come first. The palette shows only the actions that fit the place, and an action that closes or stops something asks first.
- New palette actions: open this folder as its own workspace, open the session in a new window, lazygit in a new tab, git worktrees, go to an agent (blocked and done first), start an agent in a new pane, split and zoom, rename and new tabs, stop a session, update herdspace, the Ghostty keys, the Herdr checks, and a short table of the keys.

## [0.9.0] - 2026-11-24

### Added

- `herdspace keys normal` gives `Cmd+T`, `Cmd+W`, and `Cmd+K` back to Ghostty on a client, and `herdspace keys herdr` sends them to Herdr again. `herdspace keys` shows the current keys.
- The client setup turns on the `ssh-env` feature of Ghostty in a new `herdspace ssh` block. When you type `ssh` to a server without herdspace, Ghostty sends `TERM=xterm-256color`, so `clear` and other commands work there. It writes nothing on the server.

### Changed

- With the latest release already installed, `herdspace update` says that nothing is new, and runs no setup. To run the setup again anyway, run `herdspace update --force`.

### Fixed

- `herdspace help` no longer prints a line of the script. An unknown command, for example `herdspace --update`, prints one error line, suggests `herdspace update`, and says where the help is, as git and the GNU tools do.
- The move of the bash exports to `~/.zshenv` no longer fails its test when other lines of `~/.zshenv` also change a variable, for example `PATH`. The test now compares only the moved lines in bash and in zsh.
- After an export with a quoted value over more than one line, the scan of the bash files finds the later exports again. Before, it kept each later export as a line to move by hand.

## [0.8.0] - 2026-11-23

### Added

- `herdspace update` updates to the latest release with the role and the options of your last setup, after a checksum test. `herdspace --version` and `herdspace version` show the installed and the latest version. When a new release exists, the herdspace shell prints one line, at most once a day. It asks GitHub in the background, and `HERDSPACE_UPDATE_CHECK=0` turns it off.

- On Linux, when zsh is your login shell, the setup finds the plain `export` lines that are only in `~/.bashrc` or `~/.bash_profile`. At a terminal, it asks whether to move them to a marked block in `~/.zshenv`, so that zsh, the Herdr panes, and the agents have the variables. It never shows a value, backs up each file with mode 600 first, and puts the files back if a test after the move fails.

### Changed

- herdspace keeps its Neovim files in `~/.config/herdspace-nvim`, and never writes in your `~/.config/nvim`. The herdspace shell sets `NVIM_APPNAME=herdspace-nvim` only if you have no `~/.config/nvim`, so `nvim` starts your own Neovim if you have one. The Neovim files of an older herdspace move out of `~/.config/nvim` to a backup folder. A folder with a file that you changed stays.

### Fixed

- An update asks no question about a file that herdspace wrote and you did not change, also for an install from before the manifest. The setup knows the hash of each older herdspace version of each file.

## [0.7.0] - 2026-11-22

### Changed

- herdspace never replaces your `~/.zshrc`. It adds a marked block that loads the herdspace shell from `~/.config/herdspace/zshrc.zsh`. With no `~/.zshrc`, the setup writes a short one with the block, and your own lines go below it. The `~/.zshrc` of an older herdspace gets this layout, after a backup, and your own lines from it stay at its end, each behind `# `.
- For your own `~/.zshrc`, the setup asks whether to add a block that loads the full herdspace shell, a block that loads only the shell extras, or nothing.
- The shell extras add and never replace: an alias, a function, a variable, or a key that you set before them stays yours. `$HERDSPACE_EXTRAS_SKIPPED` lists what they skipped.
- When more than one file differs from the herdspace version, the setup first lists them all, and asks once: review one file at a time, keep all, or replace all. In the review, `d` shows the difference of that file only, and says that `q` comes back to the question.
- Before the setup changes the login shell from bash to zsh, it names your bash files that zsh does not read. The setup guide shows how to share aliases between bash and zsh.
- herdspace never replaces your Ghostty file. It writes two marked blocks at its top, `herdspace appearance` and `herdspace keys`, and your own lines below them win. The Ghostty file of an older herdspace gets this layout after a backup, and its own lines stay.
- `--keep-terminal-look` leaves out the herdspace colors and window size of Ghostty. On Linux, the setup writes no macOS-only Ghostty setting.
- The first client run explains the herdspace keys and asks which keys to use, before it changes any key.
- Ghostty gets replacement keys for the actions that lose their keys, for example `Cmd+Option+T` for a new tab. On a Mac, `Cmd+E` and `Cmd+Shift+G` keep their Ghostty action for a selection or an open search.
- The end of a client run says when Ghostty needs a full restart.

### Fixed

- The setup asks about each changed file of a folder too, for example the Neovim files. Before, it kept them with no question and listed them as kept.

## [0.6.4] - 2026-11-21

### Changed

- When the setup changes `config.toml`, it applies the new configuration to each running Herdr session with `herdr server reload-config`. The panes keep running.
- When a running session uses an older Herdr than the installed one, the setup names it, and says how to restart it with the new version.
- The update guide explains what an update does to running sessions.

## [0.6.3] - 2026-11-21

### Security

- Each release is checked for changes after the build. The "Release check" workflow builds the release again from its tag on a clean runner, and fails if a published file differs from that build. When all files match, it signs each file with a GitHub artifact attestation.
- `tools/release.sh --publish` stops when the commit is not the head of main, when a CI check of its pull request did not pass, or when the tag already has a release. `--preflight` runs only these checks.
- `tools/repo-settings.sh` turns on immutable releases, so that nobody can change the files of a published release.
- `tools/update-versions.sh` takes a release or a commit only when it is at least 7 days old, and it never moves a pin back. `PIN_MIN_AGE_DAYS` changes the wait.
- The weekly pin check also compares the Neovim plugins of `config/nvim/lazy-lock.json` with GitHub. A locked commit that is less than 7 days old opens the issue.
- The setup guide shows how to make sure that a release is genuine, in a browser or with `gh attestation verify`. This step is optional.

## [0.6.2] - 2026-11-20

### Added

- A "From tmux" guide, `docs/tmux.md`: the Herdr key or command for each tmux action, and how to run agents side by side in panes.
- `hopen project-name.code-workspace` opens a list file by its path. `hopen .` uses the only VS Code workspace file of a folder, also when its name is not the name of the folder.
- The cheat sheet starts with a table of daily Herdr commands: start, attach, leave, stop, and delete a session. It links to the official Herdr docs.

### Changed

- Newer pinned versions: delta 0.21.2 on Linux, and newer commits of the Auto Title plugin, Oh My Zsh, and Powerlevel10k.
- The setup output links to the docs on GitHub in place of a path in the repository.
- `hopen` reads `herdspace.toml` with the newest Python 3.11 or later that it finds, for example `python3.11` beside an older `python3`. The Linux server setup installs `python3.11` when `python3` is older, as on Ubuntu 22.04.
- The README and the hopen guide say that you write the list file yourself, and where it goes.
- The hopen guide shows how to install Python 3.11 or later on each system, also for one account with no `sudo`, with uv. The Python hint of `hopen` names uv too.

### Fixed

- The Python hint of `hopen` names `apt-get` on Linux, not `brew`.
- `hopen --task` keeps the name of the task pane when the Auto Title plugin renames the new pane.

## [0.6.1] - 2026-11-20

### Changed

- The setup guide shows the `curl` command in each section, and it moves the clone to one short note. It also says that a machine with no systemd user session skips the login service with no warning.
- The update guide says that the same `curl` command installs the newest release. The cheat sheet lists the command palette key, `ff`, `fif`, `hopen --task`, and `hopen --ports`.
- The setup shows a line before each long action: the package lists, each package that apt sets up, and each download.
- The Linux setup installs only the system packages that are missing, with `--no-upgrade`. It no longer upgrades a package that another account of a shared server can use.

### Fixed

- The templates guide had the keys for the next pane and the previous pane the wrong way around.
- The Linux setup no longer stops with no message when `apt-get update` fails for a package source of the machine that herdspace does not use, for example a local driver repository with no signature. It shows the error, and it goes on. If the install then fails, it says what to do.

## [0.6.0] - 2026-11-13

### Fixed

- The command palette no longer offers "Find a file" with no `fzf` installed. That action needs `fzf`.

### Added

- At a terminal, the setup shows a box for each step, numbered items with marks, and colors. It shows a progress bar for the Neovim plugins and language tools, and a summary table at the end. With no terminal, or with `NO_COLOR`, the output stays plain text.
- The end of a run shows the next steps for the role, with links to the docs of the release. It lists each backup with the command that puts the file back.
- For a changed `~/.zshrc`, two more answers: keep your file and add the herdspace shell extras, or replace it and copy your own lines to `~/.zshrc.local`.
- The shell extras are in their own file, `~/.config/herdspace/extras.zsh`: `ff`, `fif`, the completion of `hopen`, the `fzf` keys, `zoxide`, `eza`, and `bat`.
- lazygit: a clearer layout with less noise, and the count of changed lines of each file. A richer delta view has line numbers, and a second view shows the changed words. A narrow pane uses portrait mode, and the branches of coding agents have their own colors.
- Neovim: `nvim .` opens the file tree with the cursor in it. Folder icons have colors by folder name, and the arrow keys preview a file as `j` and `k` do. The editor has the background of the terminal.
- Neovim: a question before quitting with unsaved changes, and wrapped lines with their indent. A Python project uses its own `.venv`. A failed download of `lazy.nvim` gives a clear message, and the start is faster.

### Changed

- The README and `install.md` say which Herdr `hopen` needs: the terminal program `herdr`. The installer on the first page of herdr.dev installs the Herdr app, a different program.
- The release check runs each option of the Quick start with the command of the README: a server, a client with SSH to a server, one machine as both, and only `hopen`.
- The question about a changed file lists the changed files first. Each answer is on its own line, and the default has a mark. `K` and `R` say how many files they affect, and `R` asks once more before it replaces the other files.
- Show the difference uses `delta` or `git diff` with colors, and first shows the own lines of the person.
- Each yes question names its default: `[Y/n] (Enter = yes)`. Homebrew no longer asks a second time before an install.
- The end of a run no longer advises `--replace-all`, and it says `1 file`, not `1 files`.
- The README starts with the setup. It names the setup script `bootstrap.sh` and the project opener `hopen`, and shows what each option installs.
- The first line of a setup run names the script and its release, for example `herdspace setup (bootstrap.sh 0.5.1): a server on macOS.`
- The docs use `my-projects` as the example list, in place of `work`.
- For a name with no list, `hopen` shows the lists that exist, suggests the closest one, and shows how to create the list.
- If `--template` splits no project, because each project has a workspace already, `hopen` says so and names `hopen --apply`.

## [0.5.1] - 2026-11-12

### Fixed

- After a failed download of the Neovim plugins, the setup still reported the step as done. The step now tries again, warns, and tries again on the next run.
- The links of the contributing guide gave a 404 on the Contributing tab of the repository. They now start at the root of the repository.

### Changed

- The herdspace agent skill knows the tasks, `hopen --ports`, and the commands that only a person runs: `ff`, `fif`, and the command palette.
- The community files `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, and `SECURITY.md` are in the `.github` folder.

## [0.5.0] - 2026-11-12

### Added

- Tasks, like `tasks.json` in VS Code: `tasks` in `herdspace.toml`, or `hopen.tasks` in a VS Code workspace file, names the commands of a project. `hopen --task test` runs one in a new Herdr pane, and `hopen --task` shows a menu.
- `hopen --find` (the shell command `ff`) opens a file that you choose with fzf, like Ctrl+P in VS Code. `hopen --grep TEXT` (the shell command `fif`) searches the files and opens a result at its line, like Ctrl+Shift+F.
- `hopen --ports` shows each TCP port that your programs listen on, with the program and its project, like the Ports view of VS Code.
- A command palette, like Ctrl+Shift+P in VS Code: `Cmd+Shift+P` on a Mac or `Ctrl+Shift+P` on Linux opens `hopen --palette` in Herdr. It runs tasks, finds files, searches, shows the ports, applies templates, and opens lazygit. Ghostty no longer opens its own command palette with that key, unless you keep the keys of your terminal.
- The guide `docs/vscode.md` lists the herdspace command or key for each VS Code action, with a Neovim cheat sheet and links to the official Neovim guides.
- The cheat sheet explains how to give each agent its own git worktree with Herdr.

## [0.4.0] - 2026-11-11

### Added

- `hopen` with no name shows a menu of the lists, and opens the one you choose. It uses fzf when it is installed, and a numbered menu when it is not.
- `hopen .` opens the current folder as one workspace, with no list, as `code .` does in VS Code. `hopen <path>` opens another folder. A list in the folder wins.
- Shell completion for `hopen` in zsh and bash. Tab completes list names, options, and template names. The server setup turns it on for zsh, and `hopen --completion zsh|bash` prints the script.
- `env_file` in `herdspace.toml`, and `hopen.envFile` in a VS Code workspace file, load the environment values of a project from a `.env` file. The approval question hides the values whose names look like secrets.
- `tests/bench-hopen.sh` measures how long `hopen` takes with 20 projects, and the testing guide has the numbers of a reference run.

### Fixed

- The Auto Title plugin could replace the name of an extra tab of a list. `hopen` now keeps the tab names for 30 seconds, as it does for template pane names.
- With bash 5, `hopen --list` and the messages of `hopen` showed a path in the home folder in full, in place of `~/...`.

## [0.3.0] - 2026-11-11

### Added

- Each setup run starts with a prerequisites step. It lists the missing items, installs them after one question, and lets you skip the optional ones. `--yes` installs them with no question.
- The setup guide has a "Before you start" list, with the official guides to turn on SSH on a server.
- New list settings for `hopen`: `hopen.session`, `hopen.parentWorkspace`, `hopen.onOpen`, `hopen.env`, and `hopen.tabs`.
- `hopen` reads a `herdspace.toml` list, the TOML list format of herdspace. It needs Python 3.11 or later.
- `hopen --convert` writes a `herdspace.toml` from a VS Code list.
- `hopen` asks before it uses the commands and environment values of a list, and again after the list changes. `--trust` approves a list with no question.
- The testing guide recommends sandboxes for tests: Docker containers for Linux, and Tart VMs for macOS.

### Changed

- The docs present `herdspace.toml` as the list format. A VS Code workspace file still works, for people who come from VS Code.
- On a macOS server, the prerequisites step makes sure that Python 3.11 or later is there, so that `hopen` can read a `herdspace.toml` list.

## [0.2.0] - 2026-11-11

### Added

- The hopen guide, `docs/hopen.md`, has every `hopen` command, and the steps to install, update, and remove it.
- The herdspace skill, `skills/herdspace`, teaches a coding agent to use `hopen` and the setup. Install it with `npx skills add MussaCharles/herdspace --skill herdspace -g`.
- `AGENTS.md` and the skills in `.agents/skills/` give coding agents the rules of this project.
- The keyboard shortcuts guide, `docs/keyboard-shortcuts.md`, lists each key that the client setup changes.
- The client option `--keep-terminal-keys` keeps the keys of Ghostty and macOS. The setup saves the choice, and `--use-herdspace-keys` changes it back.

### Changed

- The install commands in the docs use the newest release. To install a specific release, add `--version <tag>`.
- The Quick start starts with a table of the options, with a link to each one.

### Removed

- The skills `herdspace-server`, `herdspace-client`, and `herdspace-update`. `install.md`, the herdspace skill, and the `herdspace-bootstrap` skill replace them.

## [0.1.1] - 2026-11-11

The first release of herdspace.

### Added

- `hopen` opens each folder of a VS Code workspace file as a Herdr workspace in one named session. It starts the template programs again after a restart.
- Five pane templates: `plain`, `code`, `agent`, `grid`, and `review`. You can add your own.
- `bootstrap.sh server`, `client`, and `both` set up macOS, Debian, Ubuntu, and Windows with WSL with one command. A run does only what is missing, and it asks before it replaces a file that you changed.
- `install.sh` installs only `hopen` on a machine that has Herdr.
- `install.md` has steps that a coding agent follows to do the setup.
- Guides for setup, SSH, templates, WSL, updating, and testing.

[Unreleased]: https://github.com/MussaCharles/herdspace/compare/0.36.1...HEAD
[0.36.1]: https://github.com/MussaCharles/herdspace/compare/0.36.0...0.36.1
[0.36.0]: https://github.com/MussaCharles/herdspace/compare/0.35.1...0.36.0
[0.35.1]: https://github.com/MussaCharles/herdspace/compare/0.35.0...0.35.1
[0.35.0]: https://github.com/MussaCharles/herdspace/compare/0.34.0...0.35.0
[0.34.0]: https://github.com/MussaCharles/herdspace/compare/0.33.0...0.34.0
[0.33.0]: https://github.com/MussaCharles/herdspace/compare/0.32.0...0.33.0
[0.32.0]: https://github.com/MussaCharles/herdspace/compare/0.31.0...0.32.0
[0.31.0]: https://github.com/MussaCharles/herdspace/compare/0.30.1...0.31.0
[0.30.1]: https://github.com/MussaCharles/herdspace/compare/0.30.0...0.30.1
[0.30.0]: https://github.com/MussaCharles/herdspace/compare/0.29.0...0.30.0
[0.29.0]: https://github.com/MussaCharles/herdspace/compare/0.28.0...0.29.0
[0.28.0]: https://github.com/MussaCharles/herdspace/compare/0.27.1...0.28.0
[0.27.1]: https://github.com/MussaCharles/herdspace/compare/0.27.0...0.27.1
[0.27.0]: https://github.com/MussaCharles/herdspace/compare/0.26.1...0.27.0
[0.26.1]: https://github.com/MussaCharles/herdspace/compare/0.26.0...0.26.1
[0.26.0]: https://github.com/MussaCharles/herdspace/compare/0.25.1...0.26.0
[0.25.1]: https://github.com/MussaCharles/herdspace/compare/0.25.0...0.25.1
[0.25.0]: https://github.com/MussaCharles/herdspace/compare/0.24.1...0.25.0
[0.24.1]: https://github.com/MussaCharles/herdspace/compare/0.24.0...0.24.1
[0.24.0]: https://github.com/MussaCharles/herdspace/compare/0.23.1...0.24.0
[0.23.1]: https://github.com/MussaCharles/herdspace/compare/0.23.0...0.23.1
[0.23.0]: https://github.com/MussaCharles/herdspace/compare/0.22.1...0.23.0
[0.22.1]: https://github.com/MussaCharles/herdspace/compare/0.22.0...0.22.1
[0.22.0]: https://github.com/MussaCharles/herdspace/compare/0.21.0...0.22.0
[0.21.0]: https://github.com/MussaCharles/herdspace/compare/0.20.0...0.21.0
[0.20.0]: https://github.com/MussaCharles/herdspace/compare/0.19.1...0.20.0
[0.19.1]: https://github.com/MussaCharles/herdspace/compare/0.19.0...0.19.1
[0.19.0]: https://github.com/MussaCharles/herdspace/compare/0.18.0...0.19.0
[0.18.0]: https://github.com/MussaCharles/herdspace/compare/0.17.1...0.18.0
[0.17.1]: https://github.com/MussaCharles/herdspace/compare/0.17.0...0.17.1
[0.17.0]: https://github.com/MussaCharles/herdspace/compare/0.16.0...0.17.0
[0.16.0]: https://github.com/MussaCharles/herdspace/compare/0.15.0...0.16.0
[0.15.0]: https://github.com/MussaCharles/herdspace/compare/0.14.0...0.15.0
[0.14.0]: https://github.com/MussaCharles/herdspace/compare/0.13.0...0.14.0
[0.13.0]: https://github.com/MussaCharles/herdspace/compare/0.12.2...0.13.0
[0.12.2]: https://github.com/MussaCharles/herdspace/compare/0.12.1...0.12.2
[0.12.1]: https://github.com/MussaCharles/herdspace/compare/0.12.0...0.12.1
[0.12.0]: https://github.com/MussaCharles/herdspace/compare/0.11.1...0.12.0
[0.11.1]: https://github.com/MussaCharles/herdspace/compare/0.11.0...0.11.1
[0.11.0]: https://github.com/MussaCharles/herdspace/compare/0.10.0...0.11.0
[0.10.0]: https://github.com/MussaCharles/herdspace/compare/0.9.0...0.10.0
[0.9.0]: https://github.com/MussaCharles/herdspace/compare/0.8.0...0.9.0
[0.8.0]: https://github.com/MussaCharles/herdspace/compare/0.7.0...0.8.0
[0.7.0]: https://github.com/MussaCharles/herdspace/compare/0.6.4...0.7.0
[0.6.4]: https://github.com/MussaCharles/herdspace/compare/0.6.3...0.6.4
[0.6.3]: https://github.com/MussaCharles/herdspace/compare/0.6.2...0.6.3
[0.6.2]: https://github.com/MussaCharles/herdspace/compare/0.6.1...0.6.2
[0.6.1]: https://github.com/MussaCharles/herdspace/compare/0.6.0...0.6.1
[0.6.0]: https://github.com/MussaCharles/herdspace/compare/0.5.1...0.6.0
[0.5.1]: https://github.com/MussaCharles/herdspace/compare/0.5.0...0.5.1
[0.5.0]: https://github.com/MussaCharles/herdspace/compare/0.4.0...0.5.0
[0.4.0]: https://github.com/MussaCharles/herdspace/compare/0.3.0...0.4.0
[0.3.0]: https://github.com/MussaCharles/herdspace/compare/0.2.0...0.3.0
[0.2.0]: https://github.com/MussaCharles/herdspace/compare/0.1.1...0.2.0
[0.1.1]: https://github.com/MussaCharles/herdspace/releases/tag/0.1.1
