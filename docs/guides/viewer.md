# Working with files in the viewer

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: open a file of code in the viewer, move in it, search it, go to a line or a symbol, fold it, see who changed a line, read the git changes, copy text, and choose its look.

Goal: read a file of code, and check what an agent changed. The viewer never changes the file. To type, see [Working with your editor](editor.md).

## Open a file

- From the [project tree](folders.md): `Enter` on a file.
- From quick open: `Cmd+P` on a Mac, or `Alt+Space`, then `F` on Linux. See [Working with the palette and quick open](palette.md).
- From the shell: `hopen --view FILE`. `hopen --view FILE:120` opens at line 120, and `--search TEXT` marks each match.

![The code viewer: syntax colors, and the git changes as colors, with a removed line in red](../media/viewer.png)

Press `F1` or `g?` at any time to show the keys in a box. In a small pane the box has pages: `Space` shows the next page, and `b` the page before. Press `q` to quit.

## Move and search

| Job | Keys |
|-----|------|
| Scroll a line, a page, or half a page | `j` and `k`, `Space` and `b`, `d` and `u` |
| Go to the top, or the end | `g`, `G` |
| Search forward, or backward | `/`, `?`, then the text and `Enter`. `Esc` puts everything back. |
| Next, or previous match | `n`, `N` |
| Go to a line | `:` or `Ctrl+G`, then the number. `$` is the last line. |
| Go back, or forward, after a jump | `Backspace` or `Alt+Left`, `Alt+Right` |

## Go to a symbol, and show the outline

`gs` lists the functions, classes, and headings of the file. Type to filter, and press `Enter` to go. `]]` and `[[` go to the next and the previous symbol. `go` shows an outline pane at the right, and marks the symbol of your place. No language server runs. The palette has an action for each of these keys.

## Fold code

`zc` closes the fold at your place, `zo` opens it, and `za` toggles it. `zM` closes all folds and `zR` opens all of them. A closed fold shows its first line and the number of the hidden lines.

## See who changed a line

`gb` shows the author, the age, and the subject of the commit of the chosen line, in dim text after it. `gb` again hides it. `gB` shows the whole commit with its diff for this file, and `q` comes back.

## Read the git changes

The marks on the left are green for added lines, cyan for changed lines, and red where lines were removed. The lines that git removed show as red lines of their own. `]` and `[` go to the next and the previous change. `c` switches between the changes since the last commit and the changes that are not staged. `D` goes through three modes: the full diff, colors only, and the strip only.

## Copy and select

| Job | Keys |
|-----|------|
| Copy the text of the chosen line | `yy` |
| Copy the path of the file | `yp` (full) or `yP` (relative) |
| Copy `path:line` | `yl` (full) or `yL` (relative). You can give this to an agent. |
| Select lines, then copy | `v`, then `j` and `k`, then `y` |
| Select with the mouse | Drag. The text copies when you let go. |

Copying works over SSH too, if your terminal allows it (Ghostty does).

## The two looks

Run `hopen --syntax-style neovim` for the look of Neovim, or `herdspace` for the colors of your theme. See [Working with themes and looks](themes.md).

## Go further

- [View a file of code](../files.md#view-a-file-of-code): every detail.
- [The keys of the viewer](../keyboard-shortcuts.md#the-viewer): the full key table.
- [Symbols, the outline, and folds](../files.md#symbols-the-outline-and-folds)
- [Git changes as colors](../files.md#git-changes-as-colors)
- [The path at the top](../files.md#the-path-at-the-top) and [scroll past the end](../files.md#scroll-past-the-end)
- [Why a viewer and not an editor](../files.md#why-a-viewer-and-not-an-editor)
