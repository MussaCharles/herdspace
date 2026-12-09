# Working with the palette and quick open

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: find an action in the command palette, open a file with quick open, search the text of the files, and choose where the result opens.

## The command palette

Press `Cmd+Shift+P` on a Mac, or `Ctrl+Shift+P` on Linux (`Alt+Space`, then `A` also works). Type a few letters, and press `Enter`. `Esc` closes it. Each action has a group and a name, and its key or command shows at the right. Outside Herdr, run `hopen --palette`.

![The command palette: every action in groups, with its key at the right](../media/palette.png)

The palette shows only the actions that fit: the Git actions only in a git folder, and the Layout actions only in Herdr. An action that closes or stops something asks first.

## Quick open a file

Press `Cmd+P` on a Mac, or `Alt+Space`, then `F` on Linux. A popup lists the files of the project with a preview.

![Quick open: the typed letters find a file, and the preview shows it](../media/quick-open.png)

1. Type letters of the name.
2. Press `Enter`. A file of code opens in the viewer, and a Markdown file opens in the reader.
3. Press `Ctrl+E` instead to open your editor.

## Search the text of the files

In the shell, run `fif TEXT`, or `hopen --grep TEXT`. In Herdr, choose "Files: Search in the files, and open a result" in the palette. The result opens at its line with the matches marked.

![The search of the palette: each line that holds the text, with a preview](../media/search.png)

`ff` finds a file by name in the shell. Quick open and the search skip the files that `.gitignore` names. To search them, use "Files: Choose folders, and search them with the ignored files".

## Choose where the result opens

Press one of these keys instead of `Enter`:

| Key | The result opens |
|-----|------------------|
| `Ctrl+V` | In a pane on the right |
| `Alt+V` | In a pane on the left |
| `Ctrl+S` | In a pane below |
| `Alt+S` | In a pane above |
| `Ctrl+T` | In a new tab |

## Move in the lists

In the palette and quick open, type at once. Move with `Ctrl+N` and `Ctrl+P`, `Ctrl+J` and `Ctrl+K`, or the arrow keys.

## Go further

- [The command palette](../hopen.md#the-command-palette): every group and action.
- [Quick open](../hopen.md#quick-open) and [Quick open a folder](../hopen.md#quick-open-a-folder)
- [Quick open, find, and search](../files.md#quick-open-find-and-search)
- [Keys of the lists](../keyboard-shortcuts.md#quick-open-search-and-the-palette)
