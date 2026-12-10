# Files and the editor

[Documentation index](README.md) · [Cheat sheet](cheat-sheet.md) · [Words](cheat-sheet.md#words)

Scope: quick open, find and search in the files, the editor that you choose, Markdown, and the code viewer.

herdspace reads files in its own programs, and your editor edits them. The reading features are:

- [The Markdown reader](#read-a-markdown-file): rendered text, images, diagrams, a table of contents, and search. `m` shows the source.
- [The code viewer](#view-a-file-of-code): syntax colors, line numbers, search, copy keys, mouse selection, and the [key table](#the-keys-of-the-viewer) with the inline git blame (`gb`).
- [Symbols, the outline, and folds](#symbols-the-outline-and-folds) of the viewer.
- [Git changes as colors](#git-changes-as-colors), in the gutter and as backgrounds.
- [The folder view](#view-a-folder) and [the project tree](#the-project-tree), with [file icons](#file-icons).
- [The path at the top](#the-path-at-the-top) and [scroll past the end](#scroll-past-the-end).
- [The syntax style](#the-neovim-style): the herdspace colors, a look like Neovim with LazyVim, or a look like lazygit (see [the lazygit style](#the-lazygit-style)). It is a choice of colors only, and herdspace installs no Neovim.
- [The editor that you choose](#edit-a-file), for changes. [Why a viewer and not an editor](#why-a-viewer-and-not-an-editor) gives the reason.

## Why a viewer and not an editor

In this workflow, coding agents write most of the code. A person reads it, reviews it, and steers the agents. That work needs different tools from typing code by hand.

An editor carries a lot of tooling for a person who types: language servers (programs that analyze code for completion and errors), a plugin manager, completion, snippets, refactor menus, and a configuration to keep in step. That tooling costs setup time, memory, and start time, and it needs upgrades. A reviewer uses very little of it.

A reviewer needs a reader that opens at once. The [code viewer](#view-a-file-of-code) shows the [git changes](#git-changes-as-colors) of a file, the [symbols and the outline](#symbols-the-outline-and-folds), the blame of a line, and the search. It copies an exact `path:line` reference that you can give back to an agent. On 2026-12-10, `tools/bench-viewer.py` measured these numbers on an Apple M4 Pro: the process starts in 39 ms (Python alone takes 9.7 ms), and the first screen of a file of 10,000 lines takes 1.7 ms. Run the tool on your machine to get your own numbers.

When you want to type, press `e`. herdspace opens the file in the editor that you choose, at the chosen line. See [Edit a file](#edit-a-file) for the editor setting.

## Quick open, find, and search

| Action | Mac | Linux |
|--------|-----|-------|
| Open a file, a folder, or a workspace, with the recent ones first (`hopen --open`). See [Open a file, a folder, or a workspace](hopen.md#open-a-file-a-folder-or-a-workspace). | `Cmd+O` | `alt+space`, `shift+o` |
| Quick open a file of the project: in the [code viewer](#view-a-file-of-code), or in the [reader](#read-a-markdown-file) for Markdown. `Ctrl+E` opens your [editor](#edit-a-file). | `Cmd+P` | `alt+space`, `f` |
| Quick open a folder: view it, or open a shell there (`hopen --quick-folder`). See [Quick open a folder](hopen.md#quick-open-a-folder). | `Cmd+Shift+O` | `Ctrl+Shift+O`, or `alt+space`, `shift+f` |
| Find a file in the shell, and open it | `ff` | `ff` |
| Search in the files, and open a result | `fif TEXT` | `fif TEXT` |

In Herdr, a result of the search of the palette ("Files: Search in the files") opens like quick open, at its line, with the matches marked. See [Quick open](hopen.md#quick-open). `ff` and `fif` open a file of code in the viewer, and a Markdown file in the reader.

![The search of the palette: each line that holds the text, with a preview](media/search.png)

### Search the ignored files

Quick open and the search skip the files that `.gitignore` names, for example a build log or a generated file. To search them, use the palette action "Files: Choose folders, and search them with the ignored files":

1. Press `Tab` on each folder to search, and then press `Enter`. You can type to filter the folders.
2. Choose "Open a file of these folders" or "Search the text in these folders".

Only the chosen folders are read, so the search stays fast. The list of folders and the search always skip the folders of dependencies and caches: `.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.tox`, `.next`, `.gradle`, `Pods`, `DerivedData`, and `target`. A `.ignore` file in the project hides more folders, with the format of `.gitignore`. In the shell, `hopen --find --with-ignored FOLDER` and `hopen --grep TEXT --with-ignored FOLDER` do the same. Repeat `--with-ignored` for more folders.

## Edit a file

herdspace reads files with the [code viewer](#view-a-file-of-code) and the [Markdown reader](#read-a-markdown-file). They never change a file, because the agents write the code and you read it. To change a file, herdspace opens your own editor. herdspace installs no editor.

| Action | Keys |
|--------|------|
| In the viewer, the folder list, or the reader: open the file in your editor, at the chosen line | `e` |
| In quick open and in the search of the palette: open the file in your editor, in place of the viewer | `Ctrl+E` in place of `Enter` |
| In the palette: choose a file of the folder, and edit it | "Files: Edit a file in your editor" |
| In the shell: edit a file, at a line | `hopen --edit FILE:LINE`, or `hopen --edit` to choose a file first |
| Choose the editor of herdspace | `herdspace editor COMMAND`, or the palette action "herdspace: Choose the editor that herdspace opens for editing" |

herdspace picks the editor in this order. The first one that is set wins:

1. `HOPEN_EDITOR`, for herdspace only. The editor that `herdspace editor COMMAND` saves works the same way, and `HOPEN_EDITOR` wins over it.
2. `$VISUAL`.
3. `$EDITOR`.
4. `nano`, or `vi` when the machine has no `nano`.

The choice of herdspace never changes `$EDITOR` of your shell. `herdspace editor` shows the editor in use and where it comes from. `herdspace editor default` goes back to `$VISUAL`, `$EDITOR`, and `nano`.

herdspace gives the line to the editor in the form that the editor takes: `+LINE` for `nvim`, `vim`, `vi`, and `nano`, `FILE:LINE` for `hx` and `micro`, and `--goto FILE:LINE` for `code`. Another editor gets the file with no line.

An older herdspace installed its own Neovim. The setup removes it at the update, and `herdspace remove neovim` does the same by hand. See [Remove the Neovim of an older herdspace](setup.md#remove-the-neovim-of-an-older-herdspace). Your own Neovim and your own `~/.config/nvim` stay.

`HOPEN_CODE=editor` opens each file of code in your editor, not in the viewer. It still works, but the viewer is now the default for reading, and the variable will go in a later release.

### Read a Markdown file

`hopen --read FILE` shows a Markdown file, rendered, in the terminal. It shows the images of the file, and a table of contents on the left when the terminal is wide. The text fills the width of the window. It is a viewer and never changes the file. When the file changes, for example while an agent writes it, the reader shows the new text. The palette action "Files: Read a Markdown file, rendered" asks where it opens: in the popup, in a new pane on the right, on the left, below, or above, or in a new tab. The place of the last time comes first.

Inline code (a path, a command, or a key in backticks, `<code>`, or `<kbd>`) shows in the code color with no background box, so that a page with many paths stays calm. A fenced code block keeps its box, which shows where the block starts and ends.

The reader is the default for Markdown files. Quick open, the search, `ff`, and `fif` open a Markdown file in the reader, not in an editor. To open the file in your editor, press `e` in the reader, or `Ctrl+E` in place of Enter in quick open and in the search of the palette. To keep the editor for all Markdown files, set `export HOPEN_MARKDOWN=editor` in your shell.

The reader keeps the place where you stopped in each file, and opens the file there the next time. It also keeps the width of the contents and the `w` mode for all files. It keeps them in `~/.cache/herdspace/reader/settings.json`.

![The reader in a wide window: the text fills the width, and a search marks each match](media/reader-wide.png)

| Action | Keys |
|--------|------|
| Scroll a line | `j`, `k`, the arrow keys, or the mouse wheel |
| Scroll a page, or half a page | `Space` and `b`, or `d` and `u` |
| Go to the top, or the end | `g`, `G` |
| Go to the next, or the previous heading | `]`, `[` |
| Search, and go to the next or the previous result | `/`, then `n` or `N`. `Esc` clears the search. |
| Show or hide the contents | `t`, or click the arrow `«` at the bottom of the contents, or `»` at the bottom left |
| Move in the contents: the text follows the chosen heading | `h` or `Tab`, then `j` and `k`, `d` and `u`, `g` and `G`. Or click a heading. |
| Go back to the text | `l`, `Enter`, `Tab`, or `Esc` |
| Make the contents narrower, or wider | `<`, `>`, or drag the line beside the contents with the mouse |
| Show the text at most 100 cells wide, or fill the window again | `w` |
| Make the images and diagrams bigger, or smaller | `+` (or `=`), `-` |
| Follow a link | Click it, or press `o`, then the letter on the link |
| Go back, or forward again, after a link | `Alt+Left` or `Backspace`, `Alt+Right`, a click on `‹` or `›` on the status line, or the back and forward buttons of a mouse |
| Show a folder of the path at the top, in the folder view | Click the folder |
| Open the file in the editor | `e` |
| Show the keys | `?` |
| Quit | `q` |

A link opens where it points. A link to a Markdown file of the project, for example `docs/setup.md#update`, opens that file in the same reader, at the heading. A link to a heading of the same file, for example `#update`, goes to the heading. A link to another file, for example a script, opens in the editor, as quick open does. A web link opens in the browser when the reader runs on your computer. Over SSH, the server has no browser, so the reader copies the link to your clipboard, and you paste it in your browser. Herdr does not pass a web link on to Ghostty, so a `Cmd` click on a link does not work inside Herdr. The reader keeps the files that you left, as a browser does: back and forward go through them, and a new link drops the forward steps.

The images use the Kitty graphics protocol. Ghostty and Kitty support it, and Herdr passes it on to Ghostty. The reader sends each image to the terminal once. After that, the image moves like text when you scroll, so the scroll stays fast. PNG files go as they are. For a JPEG, GIF, or WebP file, the reader makes a PNG copy with `sips` on macOS, or ImageMagick (`magick`, or `convert` of ImageMagick 6) on Linux. The Linux setup installs ImageMagick. Without them, and for an image on the web, the reader shows the name of the image. To read with no images, run `hopen --read FILE --no-images`.

The reader loads the images ahead of the scroll. A background thread reads them, the images near the screen first, and the reader sends the images of the next two screens to the terminal while you read. An image that is still loading shows "Loading" and its name, so that the scroll never waits for a large file. An image that is much larger than its place on the screen goes to the terminal as a smaller copy, made with `sips`, `magick`, or `convert`. This copy matters inside Herdr: Herdr sends each image to the terminal as raw pixels, so a full-size image sends several megabytes when it first shows, and the scroll jumps. An image takes at most the width of the text and 60% of the height of the screen. `+` and `-` change the size in steps from 50% to 400%, and at a large size a tall diagram is taller than the screen, so you scroll through it. The reader keeps the size for all files.

The mouse wheel moves the text in steps at 60 frames each second: large steps first, and then smaller steps until it stops. A fast scroll therefore has steps of the same size each time. While the text moves, each frame sends at most one new image to the terminal, and the frame at the end sends the rest.

A Mermaid diagram (a code block with the language `mermaid`) shows as a picture when mermaid-cli is installed. The reader draws it with `mmdc` in the background, and shows its source until the picture is ready. The colors follow [`herdspace mode`](look.md#choose-the-light-or-dark-mode): light lines on a clear background in the dark mode, dark lines in the light mode, and a white card in the auto mode, which reads on both kinds of theme. Without `mmdc`, the reader shows the source and a note. To install mermaid-cli, run `herdspace add mermaid-cli`, or say yes when the setup asks about it. It takes about 800 MB: its npm packages and a copy of Chromium, which draws the diagrams. See [Optional tools](setup.md#optional-tools).

The reader keeps the image copies and the diagrams in `~/.cache/herdspace/reader`, and removes them after 30 days.

![The reader: the README of herdspace with its contents on the left and its images in a grid](media/reader.png)

The contents on the left show where you are: the current heading has a bar and the accent color, and the top line counts the headings. `h` or `Tab` moves the focus to them, and then `j` and `k` move through the headings. A search marks each result, and the bottom line counts them:

![The reader: the contents on the left, and a search with each result marked](media/reader-search.png)

The reader has the same interaction layer as the [code viewer](#view-a-file-of-code), from one shared module (`lib/hopen/interact.py`), so that both feel like one program:

- `yy` copies the text of the chosen line as it shows (no codes, no image lines, no lines of box drawing), `yp` and `yP` copy the path, `yl` and `yL` copy `path:line` with the line of the Markdown file under the cursor, and `ys` copies the Markdown source of the lines. `v` selects lines, and then `y` copies them as they show and `ys` copies their source.
- A drag with the mouse selects text, and the release copies it, with the same highlight as in the viewer. A double click selects a word and a triple click a line. A click on a link still follows it, and the line beside the contents still resizes them. `Shift` with the drag is the selection of the terminal.
- The strip in the gutter shows the git changes: a green bar next to a changed or an added block, and a cyan bar for a changed one. It comes from the same `git diff` as in the viewer, after the first frame.
- The end of the file scrolls past the last line, as [the viewer does](#scroll-past-the-end). `/`, the path at the top, and the reload on a change of the file work as before.
- `m` shows the file as code in the viewer, at the same place, with Markdown colors and the git changes as colors. `q` or `m` there come back to the reader, at the line where you stopped. In the viewer, `m` on a Markdown file shows it rendered. `hopen --view FILE.md` opens the source directly, and the palette action "Files: View the source of a Markdown file" does the same.

The reader keeps a map from each rendered line to its line in the file, so that the copy of `path:line`, `ys`, the strip of git, and the switch all use the lines of the file. A paragraph that wraps to more lines than it has in the file is spread over its source lines.

When the output is a pipe or a file, `hopen --read FILE` prints the rendered text with no pager.

### View a file of code

![The code viewer: syntax colors, and the git changes as colors, with a removed line in red](media/viewer.png)

`hopen --view FILE` shows a file of code in the terminal, with syntax colors, line numbers, and the git changes of the file. It is a viewer: it never changes the file, and it opens at once, also for a file of many thousand lines. To check what an agent changed, it is faster than an editor. `hopen --view FILE:120` or `--line 120` opens the file at line 120, and `--search TEXT` marks each match of TEXT.

Search: `/` searches forward and `?` searches back, and it ignores case unless the text has a capital letter (smart case). While you type, the viewer already goes to the first match and marks all matches; `Esc` goes back to where you were, and `Enter` keeps the place (`Backspace` goes back to it). The current match is bold and underlined, the other matches are in reverse colors, and the status line shows `[3/17] /text`: the number of the current match, and the number of all matches. A search that reaches an end of the file goes on at the other end, and says so. A match far to the right moves the text sideways. The viewer searches one joined copy of the text, so in a file of 100,000 lines the first search takes about 10 ms, each letter that you type after that takes 1 to 4 ms, and `n` takes no measurable time. Because `?` is the search back, the viewer shows its keys with `F1` or `g?`. The project tree shows its keys with `?`, `F1`, and `g?`.

The marks on the left show the changes of the file: a green bar for added lines, a cyan bar for changed lines, and a red line where lines were removed. `]` and `[` go to the next and the previous change. By default the marks show the changes since the last commit. `c` shows only the changes that are not staged yet, and `c` again goes back. A file that git does not know yet shows all its lines as added. The viewer looks at the file four times a second, with one `stat` call each time, which costs about a thousandth of a millisecond. When the file changes, for example while an agent writes it, the viewer waits until the file has stayed the same for a tenth of a second (at most one second after the first change, so that a long write still shows), and then shows the new text and the new marks. It keeps the place where you were and the chosen line, as far as the file still has them, and the status line says which lines changed, for example `Changed on disk: lines 40-52`. A program that writes a new file and renames it over the old one is seen too. If the file is deleted, the viewer keeps its last text and says so. It also reads the marks again after `git add` or a commit.

The colors follow [`herdspace mode`](look.md#choose-the-light-or-dark-mode). The viewer knows Python, JavaScript and TypeScript, Go, Rust, Swift, C and C++, Objective-C, Java, Kotlin, C#, PHP, Ruby, Lua, shell scripts, JSON, YAML, TOML, INI files, HTML and XML, CSS, SQL, Dockerfiles, Makefiles, Markdown, and diffs. It finds the language from the name of the file, or from the first line of a script, for example `#!/usr/bin/env python3`. For another language, the viewer uses the colors of `bat` when `bat` is installed. The colors come from a small tokenizer, not from a full grammar, so some rare cases have the wrong color, for example the inside of an f-string.

Quick open and the search of the palette open a file of code in the viewer: in the focused shell at its prompt, or else in a split on the right. `Ctrl+V`, `Alt+V`, `Ctrl+S`, `Alt+S`, and `Ctrl+T` open it on a side or in a new tab, and `Ctrl+E` opens your [editor](#edit-a-file). The palette action "Files: View a file of code, with its git changes" lists the files of the folder, and asks where the viewer opens: in the popup, in a new pane on a side, or in a new tab. To keep your editor for all files of code, set `export HOPEN_CODE=editor` in your shell.

The copy keys put text on the clipboard with the terminal escape OSC 52, so that they work over SSH too (the terminal must allow it: Ghostty and iTerm2 do, and Herdr passes it on). On the computer that you sit at, not over SSH, the viewer also runs `pbcopy` (Mac), `wl-copy` (Wayland), `xclip`, or `xsel`, for a terminal that blocks OSC 52, and for text longer than 100,000 bytes, which the escape does not carry. Over SSH, only the escape runs, because a clipboard command would fill the clipboard of the server. The message on the status line says what was copied, and by which way. The text of the lines is as the viewer shows it: tabs are spaces, and a control character is a replacement character.

You can also select text with the mouse. Press the left button on a cell, drag to another cell, and let go. The viewer copies the text from the first cell to the last cell, across lines, and says `Copied 3 lines` (or `Copied 12 characters`). The text is the text of the file, with no line numbers, git marks, or header. The selected cells show in the selection color of the [theme](look.md#the-colors-of-the-viewer-the-tree-and-the-reader) while you drag, and stay until a click or `Esc`. The copy works as the copy keys do. The `v` selection of lines uses the same color. Hold `Shift` while you drag if you want the terminal to select the text instead: Ghostty then selects with its own selection, and the viewer sees nothing.

Herdr passes the mouse to the program in a pane when the program asks for it, and the viewer asks for it. See [what Herdr 0.9.5 passes on](#the-mouse-in-herdr). A drag redraws the selected rows from a cache and takes about 0.16 ms for each event in a file of 10,000 lines.

#### Symbols, the outline, and folds

![Go to a symbol: type to filter the symbols of the file](media/viewer-symbols.png)

![The outline pane at the right, with the symbols of the file](media/viewer-outline.png)

The viewer finds the symbols of a file with no language server, from a few patterns for each language in the table `DEFS` of `lib/hopen/syntax.py`: `def` and `class` in Python, `func` and `type` in Go, `fn`, `struct`, `enum`, `trait`, and `impl` in Rust, `function`, `class`, and a constant with an arrow function in JavaScript and TypeScript, `class`, `struct`, `enum`, `protocol`, `func`, and `extension` in Swift, and also C and C++, Java, Kotlin, C#, PHP, Ruby, Lua, shell, SQL, and Makefiles. In Markdown, the headings are the symbols. In YAML and JSON, the keys of the top two levels are, and in TOML and INI the tables. The tokenizer knows the comments and the strings, so a `def` in a comment or in a string does not count. The indentation (Python, YAML, Ruby, Lua, and shell scripts), the braces (the C family, Go, Rust, Swift, JavaScript, and JSON), or the headings (Markdown and TOML) give the body of each symbol, so a method shows under its class in the list and in the outline.

The scan runs once in a thread after the first frame, and again after the file changes on disk, so the first frame and the scroll never wait for it. In a file of 100,000 lines, it takes about 0.13 seconds. Before it ends, `gs` says that it is still looking.

The same scan gives the folds: the body of a symbol, and each block of a deeper indentation or of braces. `zc` closes the innermost fold that holds your place, and the place moves to its first line. A closed fold shows as its first line, with the number of the hidden lines after it (`⋯ 12 lines`), and it counts as one line when you scroll. `zo` opens the closed fold that hides your place, `za` toggles, `zM` closes all folds, and `zR` opens all of them. A search match, `:`, `gs`, and `]` or `[` to a change open the closed folds that hide their line. A copy (`yy`, `v`, or the mouse) copies the text of the file, with the folded lines. The deleted lines of git in a closed fold are hidden with it, and the fold stays closed when the file loads again.

The outline pane needs a window of 70 columns or more. It takes a quarter of the width (22 to 40 cells). The choice (shown or hidden) is kept in `~/.cache/herdspace/viewer/settings.json`. The icons of the kinds are Nerd Font glyphs when the [file icons](#file-icons) are on, and a letter for each kind when they are off.

![Closed folds: the first line of each fold, and the number of the hidden lines](media/viewer-folds.png)

The viewer keeps the place where you stopped in each file, and the choice of `c`, in `~/.cache/herdspace/viewer/settings.json`.

#### The keys of the viewer

![The inline git blame of the chosen line: the author, the age, and the subject of the commit](media/viewer-blame.png)

| Action | Keys |
|--------|------|
| Scroll a line | `j`, `k`, the arrow keys, or the mouse wheel |
| Scroll a page, or half a page | `Space` and `b`, or `d` and `u` |
| Go to the top, or the end | `g`, `G` |
| Move the text to the left or the right, for long lines | `h` and `l`, the left and right arrow keys, or the wheel with `Shift`. `0` goes back to the start of the lines. |
| Go to the next, or the previous change | `]`, `[` |
| Show the changes since the last commit, or only the changes that are not staged | `c` |
| Go to a line | `:` or `Ctrl+G`, then the number and `Enter`. `$` is the last line, and `+20` and `-20` go 20 lines down and up from the chosen line. |
| Go to a symbol (a function, a class, a heading) | `gs`, then type to filter the list, `Up` and `Down` to move, and `Enter` to go. The palette action "Files: Go to a symbol in the viewer" does the same. In the Markdown reader, `gs` lists the headings. |
| Go to the next, or the previous symbol of the top level | `]]`, `[[` (a single `]` or `[` is still the next change) |
| Show or hide the outline, a pane of the symbols at the right | `go`. It marks the symbol of your place. `Tab` moves the focus to the outline and back, `j` and `k` choose, `Enter` goes, `Esc` gives the focus back, and a click goes to a symbol. The palette action "Files: Show or hide the outline of the viewer" does the same. |
| Show or hide the git blame of the chosen line (who changed it, and when), or show its commit | `gb` shows the author, the age, and the subject of the commit in dim text after the line, `gB` shows the commit with its message and the diff for this file (`q` comes back). `Not committed yet` marks a line that no commit holds. git runs once in a thread after the first frame and again after a change on disk or in git. The choice is kept. The palette actions "Files: Show or hide the git blame of the line in the viewer" and "Files: Show the commit of the line in the viewer" press these keys. |
| Close, open, or toggle the fold under your place | `zc`, `zo`, `za` |
| Close, or open, all folds | `zM`, `zR`. The palette actions "Files: Close all folds in the viewer" and "Files: Open all folds in the viewer" do the same. |
| Search forward, or backward | `/` or `?`, then the text and `Enter`. The matches show while you type, and `Esc` puts everything back. An empty answer repeats the last search. |
| Go to the next, or the previous match | `n`, `N` (`n` goes on in the direction of the last search). `Esc` clears the search. |
| Go back, or forward again, after a jump | `Backspace` or `Alt+Left`, `Alt+Right`, or the back and forward buttons of a mouse |
| Choose a line | Click it |
| Show a folder of the path at the top, in the folder view | Click the folder |
| Keep this file in its own pane, when the tree opened the viewer (the tree opens its next file in a new pane) | `p` |
| Copy the path of the file | `yp` (absolute) or `yP` (relative to the folder where the viewer runs) |
| Copy `path:line` of the chosen line (with no chosen line, the fourth line of the screen, where a jump puts its line) | `yl` (absolute) or `yL` (relative) |
| Copy the text of the chosen line | `yy` |
| Select text with the mouse, and copy it | Drag with the left button. The text copies when you let go of the button. A double click selects a word, and a triple click selects a line. Drag past the top or the bottom to scroll. `Esc`, or a click with no drag, clears the selection. `Shift` with the drag leaves the selection to the terminal. |
| Select lines, and copy them | `v` starts at the chosen line, `j`, `k`, `Space`, `b`, `d`, `u`, `g`, `G`, or a click move the end, `y` copies the text, `l` or `L` copy `path:first-last`, and `Esc` or `v` stop |
| Open the file in the editor, at the chosen line | `e` |
| Load the file again | `r` |
| Show the keys | `F1` or `g?` |
| Quit | `q` |

A long line goes past the right side of the window, and a `›` at its end shows that it goes on. The viewer colors at most the first 5,000 characters of a line, so that a file with one very long line, such as minified JavaScript, stays fast. It does not open a file larger than 256 MB. When the output is a pipe or a file, `hopen --view FILE` prints the file with no pager, as `cat` does.

#### The mouse in Herdr

A test in a throwaway Herdr 0.9.5 server (a program in a pane that asked for each mouse mode, and a client that sent SGR mouse reports) showed this. A program that asks for no mouse mode gets no mouse report: Herdr keeps the mouse for itself. Mode `1000` (with `1006`, the SGR form) passes the press and the release of a button. Mode `1002` adds the drag, a report with the button and the move. Mode `1003` adds the move with no button. Herdr changes the column and the row to the position inside the pane, so the program sees `1;1` at its own top left cell. A button with a modifier key passes on with the modifier bits (`4` for `Shift`). In Ghostty, `Shift` makes the terminal select the text itself, and no report leaves the terminal. The viewer asks for `1000`, `1002`, and `1006`.

### View a folder

`hopen --view FOLDER` lists the files and the folders of a folder, with the folders first. `Enter` shows the chosen file in the viewer, with all the keys of the viewer. `q` or `Backspace` in the viewer comes back to the list, at the same place. `Enter` on a folder goes into it, and `h`, `Backspace`, or `-` goes up to the folder above, with the cursor on the folder that you came from.

In a git repository, the marks on the left show the changes: a green bar for a new file, a cyan bar for a changed file or a folder with changes inside, and a red line for a removed file. The list leaves out the `.git` folder and the entries that `.gitignore` names, as quick open does. `i` shows the ignored entries, dimmed, and `i` again hides them. When a file is added or removed, or after `git add` or a commit, the list shows the change.

The list shows at once, also for a large folder. It reads only one level of the folder, and it reads the size of a file only when its row shows. git runs in the background: the first frame waits at most 30 ms for it.

Quick open for folders shows the chosen folder in this list by default. See [Quick open a folder](hopen.md#quick-open-a-folder). The palette action "Files: View the files of this folder, with their git changes" shows the current folder, and asks where the list opens.

| Action | Keys |
|--------|------|
| Move the cursor | `j`, `k`, the arrow keys, or the mouse wheel |
| Move a page, or half a page | `Space` and `b`, or `d` and `u` |
| Go to the first, or the last entry | `g`, `G` |
| Show a file, or go into a folder | `Enter`, `l`, the right arrow key, or a click on the entry |
| Go to a folder of the path at the top | Click the folder |
| Go up to the folder above | `h`, `Backspace`, `-`, the left arrow key, or the back button of a mouse |
| Search the names, and go to the next or the previous match | `/`, then `n` or `N`. `Esc` clears the search. |
| Show or hide the ignored entries | `i` |
| Open the chosen file, or the folder, in the editor | `e` |
| Read the folder again | `r` |
| Show the keys | `?` |
| Quit | `q` |

When the output is a pipe or a file, `hopen --view FOLDER` prints the names, one on each line.

### The project tree

`hopen --tree` opens a read-only project tree in a pane on the left of the current pane, so that you see the project, and the files that an agent changed, without leaving the tab. It shows the git repository of the folder of the pane, from the top of the repository, and opens the folders down to the folder of the pane. A folder in no repository shows as its own tree. In Herdr, `Cmd+B` (Mac), `Ctrl+Shift+B` (Linux), or the prefix, then `E`, runs it. The key does three things:

- With no tree in the tab, it opens one on the left, with the focus on it.
- With a tree that has no focus, it moves the focus to the tree.
- With the focus in the tree, it closes the tree.

The palette action "Layout: Show, focus, or hide the project tree on the left" does the same. The tree never creates, renames, moves, or deletes a file.

Each row has the color of its git status: green for an added file, yellow for a changed file, cyan for a file that git does not know yet, red and struck through for a deleted file, pink for a conflict, and dim for a file that `.gitignore` names. A folder is yellow when a file inside it changed. The letter of the status is also at the right edge (`A`, `M`, `?`, `D`, `U` for a conflict, `!` for an ignored entry, and a dot for a folder with changes inside), so you do not need the colors to read it. A changed file also shows its added and removed lines, for example `+12 -3`, when its whole name fits in the pane.

Press `b` to show only the files that the branch changed, with their line counts, against the default branch: the branch that `origin/HEAD` names, or else `main`, `master`, `trunk`, or `develop`. The tree counts from the commit where the branch left the default branch, and it also shows the changes that you did not commit. Press `b` again to go back to the whole tree.

`Enter` on a file shows it in the [code viewer](#view-a-file-of-code), in a pane next to the tree. It uses the same rules as [quick open](hopen.md#quick-open): a Markdown file opens in the reader. The first `Enter` opens a viewer, and each later `Enter` shows its file in that same pane, as the preview tab of VS Code does, so that panes do not pile up. The viewer keeps its place, and the new file shows at once. The focus moves to the viewer, as before. To keep a file open in its own pane, press `p` on it in the tree, or press `p` in the viewer when it shows the file: the next `Enter` then opens a new viewer. If you closed the viewer, the next `Enter` opens a new one. The viewer for a tab is the one that the tree started, found through a small file in `~/.local/state/hopen/previews/`; it works in the same tab and the same Herdr session only. `o` asks first where to open the file, with the menu of quick open. `d` shows the git diff of the file in a pane next to the tree: against the last commit, or against the default branch in branch mode, and the whole file for a file that git does not know. Press `Enter` in that pane to close it.

`/` runs [quick open](hopen.md#quick-open) from the tree. The tree pane is narrow, so the search makes the pane wider while it is open: 100 cells, or 70% of the tab if that is less. Herdr opens a popup only from one of its own keys, and a program in a pane cannot ask for one, so the search cannot use the popup that quick open has in other panes. `Esc` closes the search, gives the pane its old width back, and leaves the cursor where it was. `Enter` gives the width back first, and then opens the file as `Enter` does in the tree (the preview viewer next to the tree, with the same reuse rules). `Ctrl+V`, `Alt+V`, `Ctrl+S`, `Alt+S`, `Ctrl+T`, and `Ctrl+E` work as in quick open. A tree pane that is wide enough already, or the only pane of its tab, does not change.

The tree shows at once, also in a large repository, and it never waits for git. It reads only the folders that you open, with no walk of the whole repository. git runs in the background, and the colors, the letters, and the counts show when git is done. The first frame shows no color until then. After a change on the disk or in git, the tree reads again only the open folders that changed, and waits until a burst of changes has stopped, so that a burst makes one refresh. It sees a change of a file that shows on the screen. Press `r` to read everything again, for example for a change of a file that is out of sight.

| Action | Keys |
|--------|------|
| Move the cursor | `j`, `k`, the arrow keys, or the mouse wheel |
| Move a page, or half a page | `Space` and `Ctrl+B`, or `Ctrl+D` and `u` |
| Go to the first, or the last row | `g`, `G` |
| Open a folder, or go into an open folder | `l`, or the right arrow key |
| Close a folder, or go to the folder above | `h`, or the left arrow key |
| Open a file, or open or close a folder | `Enter`, or one click on the row |
| Open the file in a pane of its own, that later `Enter` keys do not reuse | `p` |
| Copy the path of the row, or the path from the top of the tree | `yp`, `yP` |
| Open the file in a pane that you choose | `o` |
| Show the git diff of the file | `d` |
| Show the files that the branch changed, or the whole tree | `b` |
| Find a file of the project (quick open), in a wider tree pane | `/` |
| Read the folders and git again | `r` |
| Show the keys | `?` |
| Close the tree | `q` |

`hopen --tree-here [FOLDER]` shows the tree in the current terminal, with no pane. Outside Herdr, the tree cannot open a file or a diff in another pane.

### The project tree follows the viewer

When a viewer of the same tab shows a file, the tree opens the folders down to that file, scrolls it into view, and puts its cursor on the row, as the Explorer of VS Code does with `explorer.autoReveal`. This holds for each way to show a file: from the tree, from quick open, from a search result, or from the folder view. It also holds when the focus moves to another viewer or reader pane of the tab: the tree follows the file of that pane. The focus stays where it is, so you can keep typing in the viewer. A file outside the tree changes nothing. In branch mode, the tree follows only a file that the branch changed.

Run `hopen --auto-reveal off` to turn it off (or `on`), or choose "Layout: Make the project tree follow the file of the viewer, or not" in the palette. `hopen --auto-reveal` with no value shows the choice. `HOPEN_AUTO_REVEAL` in the environment wins over the saved choice, which is the file `~/.config/hopen/auto-reveal`. The default is `on`.

A viewer or a reader writes only the path that it shows, to one small file for the tab in `~/.local/state/hopen/previews/`. It writes after its first frame, and again when its pane gets the focus (the viewer asks the terminal for focus reports, which Herdr sends). The tree looks at the time of that file in its idle check, one `stat` each half second, and reads the path only when the time changed. It never walks the repository.

### Git changes as colors

The viewer shows the git changes of the file as background colors, as the diff view of VS Code does. An added line has a green background over the whole width of the text. A changed line has a soft green background, and the characters that changed in it have a stronger green. The lines that git removed show where they were, as lines of their own with a red background and the old text. They have no line number and a `-` in the gutter, and the characters that changed from the new line have a stronger red. The syntax colors stay on top of the backgrounds, and the strip in the gutter stays. The changes are the ones that the strip shows: since the last commit, or not staged yet (`c`).

The deleted lines are not part of the file. A copy, a search, a selection with the mouse or with `v`, and the line numbers never include them, and a click on one chooses nothing. `]` and `[` jump to the next and the previous change, as before.

`D` goes through three modes: the full diff with the deleted lines (the default), the backgrounds with no deleted lines, and the strip only. `hopen --diff full|colors|strip` and the palette action "Layout: Choose how the viewer shows the git changes" set the mode too. `HOPEN_DIFF` in the environment wins over the saved mode, which lives in `~/.config/hopen/diff`. The colors come from the theme (`hopen --theme`): a green and a red over the background of the theme, kept apart from the text colors by a contrast test.

git runs in the background, so the first frame never waits for it: the backgrounds appear when git answers. The changed characters of a line are found only when the line is on the screen.

### The Neovim style

`hopen --syntax-style neovim` gives the viewer, the folder list, the project tree, and the Markdown reader the look of Neovim with LazyVim, for people who are used to it. It is a set of colors that herdspace draws itself. It needs no Neovim, and herdspace installs none. The palette action "Layout: Choose the syntax colors of the viewer: the herdspace style or the Neovim style" shows a sample of each style. `HOPEN_SYNTAX_STYLE` in the environment wins over the saved choice, which lives in `~/.config/hopen/syntax-style`. The default is `herdspace`, the colors of the theme on the background of the terminal, as before.

The herdspace style, and the Neovim style, in the same theme and on the same file:

![The viewer in the herdspace style](media/viewer-style-herdspace.png)

![The viewer in the Neovim style](media/viewer-style-neovim.png)

The Neovim style changes four things:

- The token kinds. The tokenizer tells control flow (`if`, `return`) from other keywords, storage words (`const`, `static`, `pub`) and the words that define a function (`def`, `fn`, `func`). It tells the name at a definition from a call, a constructor from a call, a property after a dot from a method call, a constant (`MAX_SIZE`) from a type, the built-in types (`int`, `str`, `u32`), booleans, `null` and `None`, `self` and `this`, the escapes inside a string (`\n`), and the markers `TODO`, `FIXME`, `NOTE`, and `HACK` in a comment, which show as badges. It also colors the operators and the punctuation. A parameter has its own color: the tokenizer finds the parameters of a definition on its line, from the `def` or `fn` keyword, or, for C, Java, and C#, from the definition patterns that find the symbols (see [Symbols, the outline, and folds](#symbols-the-outline-and-folds)). A name that the tokenizer cannot tie to a definition on the same line, such as a parameter that a later line uses, keeps the plain color.
- The colors. They come from the public palette and the highlight groups of the color scheme of the theme: Tokyo Night (night and day), Catppuccin (mocha and latte), Gruvbox (dark and light), Dracula, Solarized (dark and light), and One (dark and light). A theme with no scheme of its own (Nord, Kanagawa, Rose Pine, and the terminal theme) gets Tokyo Night, in its day form for a light theme. The colors are the closest that a tokenizer with no grammar can give, so a rare token has the color of a plainer kind.
- The background. The viewer paints the background of the scheme over every cell of the window: the empty lines, the space after each line, the rows past the end of the file, and the status line. The gutter (`LineNr`, and `CursorLineNr` for the chosen line), the chosen line (`CursorLine`), the path at the top and the status line (`StatusLine`), the selection (`Visual`), the search matches (`Search`, and `IncSearch` for the current one), a closed fold (`Folded`), the outline pane, and the git changes (`DiffAdd`, `DiffChange`, `DiffDelete`, and `DiffText` for the changed characters) have the colors of the same scheme. The folder list, the tree, and the reader paint the same background. A resize draws every row again with the background, so no cell shows the color of the terminal, and leaving the viewer sets the colors of the terminal back.
- The speed. The Neovim style colors a line with the finer kinds only when the line shows. A full-screen frame (50 rows of 200 columns) takes about 0.4 ms and a frame of a scroll takes about 0.07 ms, against 0.3 ms and 0.03 ms in the herdspace style.

`hopen --background auto|on|off` sets the painted background on its own, in either style: `auto` (the default) paints in the Neovim style and keeps the background of the terminal in the herdspace style, `on` paints in both, and `off` paints in neither. `HOPEN_BACKGROUND` wins over the saved choice (`~/.config/hopen/background`), and the palette action "Layout: Choose whether the viewer paints its background" sets it. A screen that is open takes a new style or background in about a second, with no restart.

### The lazygit style

`hopen --syntax-style lazygit` gives the viewer, the folder list, the project tree, and the Markdown reader the look of lazygit, for people who are used to it. It needs no lazygit. It keeps the colors of your theme and the background of your terminal. It changes five things:

- The frame. Each pane has a rounded border with a title at the top left (`Files` for the tree, the name of the folder or the file for the others) and the place at the bottom right (`3 of 40`). The border is bold green when the pane has the focus and dim when it does not. The viewer and the reader ask the terminal for focus reports, which Herdr sends, so the border follows the focus. The border takes one row and one column on each side. A pane with fewer than 8 rows or 24 columns has no frame. The picker menus have no frame.
- The chosen row. It has a blue background that is the blue of your theme, mixed with the background until the text and the git colors stay readable on it.
- The git codes. The tree and the folder list show the two letters of git before the name (` M`, `A `, `MM`, `??`). The first letter is the index, in green. The second is the work tree, in red. An untracked file or a conflict is red, and an ignored entry is dim.
- The diff colors. The viewer shows an added line on dark green and a removed line on dark red, with a stronger color on the changed characters. These are the colors of `delta`, the pager of lazygit.
- The mouse. A click counts inside the frame, so the first row of a pane is the row under its top border.

The palette action "Layout: Choose the syntax colors of the viewer" shows a sample of each style. A screen that is open takes the new style in about a second.

### Scroll past the end

At the end of a file, the viewer and the folder view keep the last line 3 lines above the status line, as VS Code does with `editor.scrollBeyondLastLine`. The rows under the last line are empty, with no line numbers and no git marks. `G`, `End`, the wheel, `j`, `Space`, a search match, and a jump to a line near the end all stop at this limit. A file that is shorter than the screen does not scroll. The reader scrolls past the end too. The project tree does not.

Run `hopen --scroll-past N` to change the number (0 to 20, and `0` turns it off), or choose "Layout: Choose how many lines the viewer scrolls past the end of the file" in the palette. `hopen --scroll-past` with no number shows the setting. `HOPEN_SCROLL_PAST` in the environment wins over the saved number, which lives in `~/.config/hopen/scroll-past`.

### The path at the top

The code viewer, the folder view, and the Markdown reader show the path of the file or the folder in the first row, as the breadcrumbs of VS Code do: `src › app › models › user.py`. The folders are dim, and the file name is bright, with its file icon when the [icons](#file-icons) are on. The path starts at the root of the git repository. In a folder with no repository, it starts at the folder of the pane. A file outside both starts at `~` (your home folder) or at `/`. If the path does not fit in the window, the folders in the middle shrink to `…` first. The file name always shows.

The viewer also shows the state of the file at the right end of the row: `changed` for a file with changes since the last commit, `new` for a file that git does not know, `staged` for a file with staged changes, and `reloaded` after the file changed on disk, until you press a key. The colors are the colors of the project tree. The state comes from the git run that the viewer already does after its first frame. Drawing the path starts no git command, and the first frame does not get slower.

A click on a folder of the path shows that folder in the [folder view](#view-a-folder). `q` there comes back to the file. In the folder view, a click on a folder of the path goes to that folder, with the cursor on the folder that you came from.

The row takes one line of the window. To get the line back, run `hopen --breadcrumbs off` (or `on`), or choose "Layout: Show or hide the path at the top of the viewer, the folder view, and the reader" in the palette. `hopen --breadcrumbs` with no value shows the choice. The variable `HOPEN_BREADCRUMBS` wins over the saved choice. The choice is the file `~/.config/hopen/breadcrumbs`. A screen that is open keeps its choice until you start it again. A window with fewer than 6 rows has no path row.

### File icons

![The project tree with a file icon before each file and folder, and the git marks at the right](media/tree-icons.png)

The tree, the folder list of the viewer (`hopen --view FOLDER`), and the results of quick open and `hopen --find` show an icon before each file and folder, as the file trees of editors do. A herdspace.toml gets a layers icon and a `.code-workspace` file gets the icon of VS Code (see [Workspace icons](hopen.md#workspace-icons)). A folder gets a closed or an open folder, and a few folders have their own icon: `.git`, `.github`, `.vscode`, `node_modules`, `src`, `lib`, `tests`, `docs`, and `bin`. A file gets its icon from its name first (`Dockerfile`, `Makefile`, `package.json`, `README.md`, `.gitignore`), and then from its extension. The icons are Nerd Font glyphs. Ghostty draws them with no patched font, because it ships the Nerd Font symbols. The colors come from the palette of the theme (see [the colors of the viewer](look.md#the-colors-of-the-viewer-the-tree-and-the-reader)), so they stay readable in a light theme.

The setting has three values. `auto` is the default: the icons show in Ghostty and in a Herdr pane, and stay off in a terminal that is not known, for example over SSH from another terminal. `on` and `off` force the choice. Run `hopen --icons off` (or `on`, or `auto`) to save it, or choose "Layout: Show or hide the file icons" in the palette. `hopen --icons` with no value shows the choice. The variable `HOPEN_ICONS` wins over the saved choice. The choice is the file `~/.config/hopen/icons`. A tree or a viewer that is open keeps its choice until you start it again.

## References

- [Herdr documentation](https://herdr.dev/tui/docs/)
- [Herdr keyboard](https://herdr.dev/tui/docs/keyboard/)
- [Herdr CLI reference](https://herdr.dev/tui/docs/cli-reference/)
