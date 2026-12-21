# Keyboard shortcuts

Scope: every key of herdspace, grouped by where it works (Herdr, the viewer, the folder view, the reader, the project tree, the Open picker, and quick open), with the Mac and Linux forms. It also lists the keys that the client setup changes, and how to keep the keys of your terminal.

## Where a key works

herdspace has two kinds of keys. The first kind works in every pane of Herdr. The second kind works only inside one program of `hopen`, while that program has the focus. This page gives the Mac form of a key first. On Linux, `Cmd` is `Ctrl+Shift`, except where the text gives another key.

| Where | What it is | Keys |
|-------|------------|------|
| Herdr | The terminal multiplexer. Its keys work in every pane. | [The keys that change](#the-keys-that-change), [Every Herdr action has a prefix key too](#every-herdr-action-has-a-prefix-key-too) |
| Viewer | `hopen --view FILE`: a file of code. | [The viewer](#the-viewer) |
| Folder view | `hopen --view FOLDER`: the files of a folder. | [The folder view](#the-folder-view) |
| Reader | `hopen --read FILE`: a Markdown file, rendered. | [The Markdown reader](#the-markdown-reader) |
| Project tree | `hopen --tree`: the tree on the left, with the git status. | [The project tree](#the-project-tree) |
| Open picker | `hopen --open`: a file, a folder, or a workspace. | [The Open picker](#the-open-picker) |
| Quick open, search, and the palette | Lists that fzf draws. | [Quick open, search, and the palette](#quick-open-search-and-the-palette) |

In every program of `hopen`, `F1` shows the keys of that program in a box. Any key closes the box. In the viewer, `g?` does the same, and in the other programs `?` does the same.

By default, the client setup changes some keys of Ghostty and macOS. With the change, Herdr and your editor use the keys of a code editor, for example `Cmd+T` for a new tab. The setup for one machine as both makes the same change.

## The keys that change

| Mac | Linux | Before, in Ghostty or macOS | With herdspace |
|-----|-------|-----------------------------|----------------|
| `Cmd+T` | `Ctrl+Shift+T` | Ghostty: a new Ghostty tab | Herdr: a new tab |
| `Cmd+W` | `Ctrl+Shift+W` | Ghostty: close the terminal | Herdr: close the tab |
| `Cmd+K` | `Ctrl+Shift+K` | Ghostty, on a Mac: clear the screen | Herdr: go to any workspace, tab, or agent |
| `Cmd+E` | `Ctrl+Shift+E` | Ghostty: search for the selected text on a Mac, or split down on Linux | Your program gets the key, for example an editor. herdspace itself does not use it. On a Mac, Ghostty still searches when you select text in Ghostty. |
| `Cmd+Shift+G` | `Ctrl+Shift+G` | Ghostty, on a Mac: go to the previous search result | Herdr: open lazygit over the pane. On a Mac, Ghostty still uses it while its search is open. |
| `Cmd+J` | `Ctrl+Shift+J` | Ghostty: scroll to the selection on a Mac, or write the screen to a file and paste its path on Linux | Herdr: show or hide the terminal below the editor (`hopen --terminal`). On a Mac, Ghostty still uses it when you select text in Ghostty. On Linux, `Ctrl+Alt+Shift+J` keeps the Ghostty action. |
| `Cmd+B` | `Ctrl+Shift+B` | Ghostty: nothing | Herdr: show, focus, or hide the project tree on the left (`hopen --tree`) |
| `Cmd+O` | | Ghostty: nothing. On Linux, `Ctrl+O` stays with the shell and the editors, so use the prefix. | Herdr: open a file, a folder, or a workspace (`hopen --open`) |
| `Cmd+Shift+O` | `Ctrl+Shift+O` | Ghostty, on Linux: split the terminal on the right | Herdr: quick open a folder (`hopen --quick-folder`). On Linux, `Ctrl+Alt+Shift+O` keeps the Ghostty split. |
| `Cmd+P` | | Ghostty: nothing | Herdr: quick open, a file in the viewer. On Linux, use `Alt+Space`, then `F`, because `Ctrl+P` stays with the shell and the editors. |
| `Cmd+Shift+P` | `Ctrl+Shift+P` | Ghostty: the command palette of Ghostty | Herdr: the command palette of `hopen` |
| | `Ctrl+Shift+F` | Ghostty: search | Your program gets the key, for example an editor that searches the project |
| `Option` | | macOS: type special characters, for example `å` | Sends `Alt`, for the `Alt` keys of Herdr and the editors |
| `Ctrl+Left`, `Ctrl+Right` | | macOS: move one Mission Control space to the left or right | Herdr: the previous or next tab |
| `Ctrl+Up`, `Ctrl+Down` | | macOS: Mission Control and the windows of the app | Herdr: the previous or next workspace |

On Linux, the `Ctrl` arrow keys reach Herdr with no change. Herdr also uses `Alt+Up` and `Alt+Down` to move between panes.

Ghostty cannot limit a key to one program. In a Ghostty window with no Herdr, the `Cmd` keys of Herdr do nothing. Use the replacement keys there.

## Replacement keys for Ghostty

The herdspace keys give each Ghostty action that loses its key a replacement key. Herdr and the editors do not use these keys.

| Ghostty action | Mac | Linux |
|----------------|-----|-------|
| A new tab | `Cmd+Option+T` | `Ctrl+Alt+Shift+T` |
| Close the tab | `Cmd+Option+W` (a default key of Ghostty) | `Ctrl+Alt+Shift+W` closes the split or the tab |
| Clear the screen | `Cmd+Option+K` | |
| The command palette of Ghostty | `Cmd+Option+Shift+P` | `Ctrl+Alt+Shift+P` |
| Search | `Cmd+F` (no change) | `Ctrl+Alt+Shift+F` |
| Split down | | `Ctrl+Alt+Shift+E` |
| Split right | | `Ctrl+Alt+Shift+O` |
| Write the screen to a file, and paste its path | | `Ctrl+Alt+Shift+J` |

To close one split on a Mac, type `exit` in it.

## The question about the keys

The first client run asks which keys to use, before it changes any key. It shows each key that Herdr gets, the replacement keys, and that `Option` sends `Alt`. With no terminal, the setup uses the herdspace keys, and it prints the same text. A later run keeps the choice and does not ask again.

## Your Ghostty file

herdspace never replaces `~/.config/ghostty/config.ghostty`. It writes three marked blocks at the top of the file:

| Block | What it holds | To leave it out |
|-------|---------------|-----------------|
| `herdspace appearance` | The background, the opacity, the window size, and on a Mac the blur and the tab title bar | `--keep-terminal-look` |
| `herdspace keys` | The keys of the table above, the replacement keys, and on a Mac, `Option` as `Alt` | `--keep-terminal-keys` |
| `herdspace ssh` | `shell-integration-features = ssh-env`, for a [server without herdspace](ssh.md#the-terminal-type-on-a-server) | Put your own `shell-integration-features` line below the blocks |

Put your own lines below the blocks. Ghostty uses the last value of each setting, so your value wins over the herdspace value. For example, a `window-position-x` line of yours stays, and your own `background` replaces the herdspace one. The file of an older herdspace gets this layout after a backup, and its own lines stay below the blocks.

After a change of `background-opacity` or `macos-titlebar-style`, quit Ghostty and start it again. A new window does not load these two settings.

## Every Herdr action has a prefix key too

The prefix key of Herdr is `Alt+Space`. Press it, release it, and then press the key of the action. These keys work with no change to the terminal:

| Action | Prefix key |
|--------|-----------|
| New tab | `Alt+Space`, then `C` |
| Close the pane | `Alt+Space`, then `X` |
| Close the tab | `Alt+Space`, then `Shift+X` |
| Go to any workspace, tab, or agent | `Alt+Space`, then `G` |
| Previous or next tab | `Alt+Space`, then `P` or `N` |
| Next or previous pane | `Alt+Space`, then `Tab` or `Shift+Tab` |
| lazygit | `Alt+Space`, then `D` |
| The command palette of `hopen` | `Alt+Space`, then `A` |
| Quick open a file | `Alt+Space`, then `F` |
| Open a file, a folder, or a workspace | `Alt+Space`, then `Shift+O` |
| Quick open a folder | `Alt+Space`, then `Shift+F` |
| Show or hide the terminal below the editor | `Alt+Space`, then `T` |
| Show, focus, or hide the project tree | `Alt+Space`, then `E` |

These keys of Herdr also work with the prefix, and herdspace does not change them:

| Action | Prefix key |
|--------|-----------|
| Split right, or split down | `Alt+Space`, then `V` or `-` |
| Move to the pane on the left, below, above, or on the right | `Alt+Space`, then `H`, `J`, `K`, or `L` |
| Zoom the pane, or return | `Alt+Space`, then `Z` |
| Swap the pane with the pane on a side | `Alt+Space`, then `Shift+H`, `Shift+J`, `Shift+K`, or `Shift+L` |
| Move the pane next to its neighbor, or switch the direction of a stack | No key. Use the palette actions "Layout: Move the pane ..." and "Layout: Switch the direction of the stack" |
| Resize mode | `Alt+Space`, then `R` |
| Go to tab 1 to 9 | `Alt+Space`, then `1` to `9` |
| New workspace, or new worktree for an agent | `Alt+Space`, then `Shift+N` or `Shift+G` |
| Rename the tab | `Alt+Space`, then `Shift+T` |
| Copy mode | `Alt+Space`, then `[` |
| Show every active key | `Alt+Space`, then `?` |
| Leave, and keep every program running | `Alt+Space`, then `Q` |
| Open the scrollback of the pane in `$EDITOR` | `Alt+Space`, then `Shift+E` |

`Alt+Space`, then `E` is a key that both Herdr and herdspace want. Herdr has it by default for the scrollback in `$EDITOR`. The herdspace configuration binds it to the project tree, and a key that a configuration binds wins over a default key of Herdr. So `E` shows the tree, and the herdspace configuration moves the scrollback in `$EDITOR` to `Alt+Space`, then `Shift+E` (the setting `edit_scrollback`). See [Keys in conflict](#keys-in-conflict).

## The prefix key

herdspace sets the prefix to `Alt+Space`, which is `Option+Space` on a Mac. One hand presses both keys. Herdr and tmux use `Ctrl+B` by default.

Herdr cannot pass the prefix key on to the program in a pane. A prefix takes its key from every program inside Herdr. For that reason, herdspace uses a key that the shell, the editors, lazygit, fzf, and the agents do not use. In zsh, `Alt+Space` expands the history, as `Tab` after `!!` also does.

On a Mac, Ghostty sends `Option` as `Alt`, because the herdspace Ghostty file sets `macos-option-as-alt`. If you keep the keys of your terminal (`--keep-terminal-keys`), add `macos-option-as-alt = true` to your Ghostty file. Else `Option+Space` types a space. If Raycast, Alfred, or another app uses `Option+Space`, that app gets the key first. Give the app another key. On Linux, GNOME and KDE use `Alt+Space` for the window menu. Turn off that shortcut in the keyboard settings.

To change the prefix, open the command palette and choose "herdspace: Change the Herdr prefix key". The right side of the row shows the current prefix. The list offers `Alt+Space`, `Ctrl+A`, `Ctrl+S`, and `Ctrl+B`, and "Another key" for a key that you type. You can also run the command:

```bash
herdspace prefix ctrl+a
```

`herdspace prefix` with no key shows the current prefix. `herdspace prefix default` goes back to `Alt+Space`. Herdr checks the key first, and each running session uses the new key at once. The choice is in `~/.config/herdspace/prefix`, and an update of herdspace keeps it. The palette and its hints show the current prefix. These docs show `Alt+Space`.

The [cheat sheet](cheat-sheet.md) has every key for daily use. The [keyboard docs of Herdr](https://herdr.dev/tui/docs/keyboard/) list every key of Herdr, and explain the prefix key.

## The viewer

`hopen --view FILE` shows a file of code. It never changes the file. `F1` or `g?` shows these keys in a box. In a window of 80 columns or more, the box has two columns. When the keys do not fit in a small pane, the box has pages: `Space` shows the next page, `b` the page before, and any other key closes the box. The key `?` is the search backward here, so it is not the help key. The [files guide](files.md#view-a-file-of-code) explains each feature.

| Task | Keys |
|------|------|
| Move one line, a page, or half a page | `j` and `k`, `Space` and `b`, `d` and `u` (or the arrow keys and the wheel). `Ctrl+F` and `Ctrl+B` also move a page, and `Ctrl+D` and `Ctrl+U` half a page, as in every screen of `hopen`. |
| Go to the top, or the end | `g`, `G` |
| Move the text left or right, or to the start of the line | `h` and `l`, the left and right arrow keys, or the wheel with `Shift`. `0` goes back to the start. |
| Go to a line | `:` or `Ctrl+G`, then the number. `$` is the last line, and `+20` and `-20` move from the chosen line. |
| Search forward, or backward | `/`, `?`, then the text and `Enter`. The matches show while you type, and `Esc` puts everything back. An empty answer repeats the last search. |
| Next, or previous match | `n`, `N` (`n` goes on in the direction of the last search) |
| Clear the search and the selection | `Esc` |
| Next, or previous change of git | `]`, `[` |
| Show the changes since the last commit, or only the changes that are not staged | `c` |
| Change the diff colors: full, colors only, or strip only | `D` |
| Go to a symbol (a function, a class, a heading) | `gs`, then type to filter the list, `Up` and `Down` to move, and `Enter` to go. In the reader, `gs` lists the headings. |
| Next, or previous symbol of the top level | `]]`, `[[` |
| Show or hide the outline pane, a pane of the symbols at the right | `go`. It marks the symbol of your place. `Tab` moves the focus to it and back. In the pane: `j`, `k`, `Enter` (go), `Esc` (give the focus back), or a click. |
| Close, open, or toggle the fold under your place | `zc`, `zo`, `za` |
| Close, or open, all folds | `zM`, `zR` (also palette actions) |
| Show or hide the git blame of the chosen line (who changed it, and when), or show its commit | `gb` shows the author, the age, and the subject after the line, and `gB` shows the commit with its message and the diff of this file (`q` comes back). The choice is kept. |
| Copy the path, absolute or relative | `yp`, `yP` |
| Copy `path:line`, absolute or relative (with no chosen line, the fourth line of the screen) | `yl`, `yL` |
| Copy the text of the chosen line | `yy` |
| Select lines, then copy the text, or copy `path:first-last` | `v` starts at the chosen line. `j`, `k`, `Space`, `b`, `d`, `u`, `g`, `G`, or a click move the end. `y` copies the text, `l` or `L` copy `path:first-last`, and `Esc` or `v` stop. |
| Select with the mouse, and copy when you let go | Drag with the left button. A double click selects a word, and a triple click selects a line. Drag past the top or the bottom to scroll. `Esc`, or a click with no drag, clears the selection. `Shift` with the drag leaves the selection to the terminal. |
| Choose a line, or go to a folder of the path at the top | Click |
| Go back, or forward, after a jump or a file change | `Backspace` or `Alt+Left`, `Alt+Right`, or the back and forward buttons of a mouse |
| Keep the file in its own pane (when the tree opened the viewer, its next file opens in a new pane) | `p` |
| Edit the file at the chosen line | `e` |
| Load the file again | `r` |
| Show a Markdown file rendered, in the reader | `m` |
| Choose the syntax style and the background | The palette actions in the Layout group |
| Show the keys, or quit | `F1` or `g?`, `q` |

## The folder view

`hopen --view FOLDER` lists the files and the folders of one folder. `F1` or `?` shows these keys.

| Task | Keys |
|------|------|
| Move one row, a page, or half a page | `j` and `k` (or the arrow keys and the wheel), `Space` and `b`, `d` and `u` |
| Go to the first, or the last row | `g`, `G` |
| Show a file in the viewer, or go into a folder | `Enter`, `l`, the right arrow, or a click on the chosen row |
| Go up a folder, with the cursor on the folder that you came from | `h`, the left arrow, `Backspace`, `-`, or the back button of a mouse |
| Search the names, and go to the next or the previous match | `/`, then `n` and `N`. `Esc` clears the search. |
| Show or hide the ignored files | `i` |
| Go to a folder of the path at the top | Click the folder |
| Edit the chosen file or folder, or load the list again | `e`, `r` |
| Show the keys, or quit | `F1` or `?`, `q` |

## The Markdown reader

`hopen --read FILE` shows a Markdown file rendered, with the contents on the left. `F1` or `?` shows these keys. The key `?` is the help here, and the search is `/` only.

| Task | Keys |
|------|------|
| Move one line, a page, or half a page | `j` and `k`, `Space` and `b`, `d` and `u` |
| Go to the top, or the end | `g`, `G` |
| Search, next match, previous match | `/`, `n`, `N`. `Esc` clears the search. |
| Next, or previous heading | `]`, `[` |
| Go to a heading from a list | `gs` |
| Show or hide the contents | `t`, or click the arrow `«` at the bottom of the contents, or `»` at the bottom left |
| Move in the contents: the text follows the chosen heading (or click a heading) | `h` or `Tab`, then `j` and `k`, `d` and `u`, `g` and `G` |
| Go back to the text | `l`, `Enter`, `Tab`, or `Esc` |
| Make the contents wider, or narrower | `>`, `<`, or drag the line beside the contents with the mouse |
| Show the text at most 100 cells wide, or let it fill the window again | `w` |
| Make the images and diagrams bigger, or smaller | `+` (or `=`), `-` |
| Follow a link | Click it, or press `o`, then the letters that show beside the link |
| Copy the path, `path:line`, the text, or the Markdown source | `yp` and `yP`, `yl` and `yL`, `yy`, `ys` |
| Select lines, or select with the mouse | `v`, drag |
| Show the Markdown source in the viewer | `m` |
| Go back, or forward, after a link | `Backspace` or `Alt+Left`, `Alt+Right`, a click on `‹` or `›` on the status line, or the back and forward buttons of a mouse |
| Edit the file, or load it again | `e`, `r` |
| Show the keys, or quit | `F1` or `?`, `q` |

## The project tree

`hopen --tree` (or `Cmd+B`, Linux: `Ctrl+Shift+B` or `Alt+Space`, then `E`) shows a tree of the project on the left, with the git status of each file. `F1`, `?`, or `g?` shows these keys.

| Task | Keys |
|------|------|
| Move one row, a page, or half a page | `j` and `k` (or the arrow keys and the wheel), `Space` and `PageUp` (`Ctrl+F` and `Ctrl+B` also page), `Ctrl+D` and `u` (`Ctrl+U` too) |
| Go to the first, or the last row | `g`, `G` |
| Open a folder (or go into an open one), or close it (or go to the folder above) | `l` or the right arrow, `h` or the left arrow |
| Open or close a folder, or show a file in the viewer pane that the tree reuses | `Enter`, or a click on the chosen row |
| Keep a file in its own pane | `p` |
| Open a file, and choose where | `o` |
| Show the git diff of a file, in a pane on the right | `d` |
| Show the files that changed against the default branch, or go back to the tree | `b` |
| Find a file (this runs quick open) | `/` |
| Copy the path of the row, or the path from the top of the tree | `yp`, `yP` |
| Load the tree again | `r` |
| Show the keys, or close the tree | `F1`, `?`, or `g?`, `q` |

## The Open picker

`hopen --open` (or `Cmd+O`, or `Alt+Space`, then `Shift+O`) opens a file, a folder, or a workspace. `F1` or `?` shows these keys.

| Task | Keys |
|------|------|
| Filter the list | Type |
| Move | `Up` and `Down`, `Ctrl+P` and `Ctrl+N`, `PageUp` and `PageDown`, `Home` and `End` |
| Open a file or a workspace, or go into a folder | `Enter` |
| Go into the folder under the cursor | The right arrow |
| Open the folder under the cursor as a workspace | `Tab` or `Ctrl+O` |
| Delete a letter of the filter, or go up a folder when the filter is empty | `Backspace` or the left arrow |
| Clear the filter | `Ctrl+U` |
| Go to the recent folders and workspaces | `Ctrl+R` |
| Go to a path | Type `~/` or `/` at the start, and end a folder with `/` |
| Clear the filter, or close | `Esc` (`Ctrl+C` and `Ctrl+G` close at once) |
| Show the keys | `F1` or `?`. You cannot type `?` in the filter. |

## Quick open, search, and the palette

Quick open (`Cmd+P`, Linux: `Alt+Space`, then `F`), quick open for folders (`Cmd+Shift+O`, Linux: `Ctrl+Shift+O`), the search (`fif TEXT`), and the command palette (`Cmd+Shift+P`, Linux: `Ctrl+Shift+P`, or `Alt+Space`, then `A`) are lists that fzf draws. Type to filter, use the arrow keys (or `Ctrl+N` and `Ctrl+P`) to move, `Enter` to choose, and `Esc` to close. Their header shows the keys that choose the place.

| Task | Keys |
|------|------|
| Open the result in a new pane on the right, on the left, below, or above | `Ctrl+V`, `Alt+V`, `Ctrl+S`, `Alt+S` |
| Open the result in a new tab | `Ctrl+T` |
| Open the file in your editor (quick open and search) | `Ctrl+E` |

Outside Herdr, there is no pane to open, so these keys do nothing.

## Keys in conflict

Some keys have a different meaning in two programs. These are the places where the same key does different things.

The moving keys are the same in the viewer, the folder view, the reader, and the tree: `j` and `k`, `Space` and `Ctrl+F` for a page down, `Ctrl+B` and `PageUp` for a page up, `Ctrl+D` and `Ctrl+U` for half a page, `g` and `G`, and the arrow keys. A test checks the control keys in the tree and the folder view. `e`, `r`, `q`, and `F1` also mean the same in all of them.

herdspace keeps a key that Neovim, less, or lazygit users know, and does not change it to make two screens equal. The viewer keeps `?` for the search backward (as in Vim and less), and the tree keeps `d` and `b` for the git diff and the branch changes (as in lazygit, where a key names an action). In the tree, `d` and `b` are not paging keys, so use `Ctrl+D` and `Ctrl+B` there. The keys below stay different on purpose, and each row says where.

| Key | What it does | Where |
|-----|--------------|-------|
| `?` | Search backward | Viewer. Its help is `F1` or `g?`. |
| `?` | Show the keys | Folder view, reader, tree, and Open picker. `F1` works in all of them. |
| `b` | Page up | Viewer, folder view, and reader |
| `b` | Changes against the default branch | Project tree (its page up is `PageUp`) |
| `d` | Half page down | Viewer, folder view, and reader |
| `d` | Git diff of the file | Project tree (its half page down is `Ctrl+D`) |
| `o` | Open a link | Reader |
| `o` | Open a file and choose where | Project tree |
| `-` | Go up a folder | Folder view |
| `-` | Make the images smaller | Reader |
| `h` and `l` | Move the text left and right | Viewer |
| `h` and `l` | Go up and into a folder | Folder view |
| `h` and `l` | Close and open a folder | Project tree |
| `[` and `]` | Previous and next change of git | Viewer |
| `[` and `]` | Previous and next heading | Reader |
| `/` | Search the text | Viewer and reader |
| `/` | Search the names | Folder view |
| `/` | Find a file with quick open | Project tree |
| `Alt+Space`, then `E` | Show the project tree (herdspace) | Herdr. The herdspace binding wins over the default of Herdr (the scrollback in `$EDITOR`), which moved to `Alt+Space`, then `Shift+E`. |
| `Alt+Space` | The prefix of herdspace | Raycast, Alfred, and the window menu of GNOME and KDE also use it. See [The prefix key](#the-prefix-key). |
| `Cmd+E`, `Cmd+Shift+G`, `Cmd+J` | A Ghostty action with a selection or an open search | Ghostty gets the key first in these cases. See [The keys that change](#the-keys-that-change). |

The viewer, the folder view, the reader, and the tree send `e` to your editor, `r` to load again, and `q` to quit in the same way. In quick open and the search, `Ctrl+E` opens the editor.

## Move in the lists

The Goto picker of Herdr and the lists of herdspace use different keys. See [Move in the lists](navigation.md#move-in-the-lists).

## Keep the keys of your terminal

To keep the keys of Ghostty and macOS, add `--keep-terminal-keys` to the client setup:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- client --keep-terminal-keys
```

The option works with `both` too. With it, the setup does these things:

- It removes the `herdspace keys` block from your Ghostty file, so Ghostty uses its default keys again.
- On a Mac, `Option` types special characters again.
- On a Mac, if the setup took the `Ctrl` arrow keys before, they go back to Mission Control.

The setup saves the choice in `~/.config/herdspace/keys`. A later run keeps the choice, so you do not need to add the option again.

To use the herdspace keys again, add `--use-herdspace-keys`:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- client --use-herdspace-keys
```

## Switch the keys later

Run these commands on the client, the machine where Ghostty runs:

| Command | Effect |
|---------|--------|
| `herdspace keys` | Show the current keys. |
| `herdspace keys normal` | Give the keys back to Ghostty, as `--keep-terminal-keys` does. |
| `herdspace keys herdr` | Send the keys to Herdr again, as `--use-herdspace-keys` does. |

The command runs the setup of the installed version again with the option, and it saves the choice for later updates. Then quit Ghostty and start it again, so that the keys load.

Ghostty cannot change a key only while a program runs. For that reason, the keys cannot switch by themselves when you open or leave Herdr. See [the Ghostty discussion](https://github.com/ghostty-org/ghostty/discussions/9902).

To keep only the Mission Control shortcuts on a Mac, and change the other keys, add `--skip-mission-control` in place of `--keep-terminal-keys`.

## Windows

WSL uses Windows Terminal, not Ghostty. The [Windows with WSL guide](windows-wsl.md) has the steps for its keys.

## References

- [Herdr keyboard](https://herdr.dev/tui/docs/keyboard/): the prefix key, every default key, and the Goto picker.
- [The `config.toml` reference of Herdr](https://herdr.dev/tui/docs/config-reference/): each key that `config.toml` can set.
- [fzf](https://github.com/junegunn/fzf): the keys of the herdspace lists.
