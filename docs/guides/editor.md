# Working with your editor

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: open a file in your own editor from herdspace, and choose which editor it opens.

herdspace installs no editor. It reads files in the [viewer](viewer.md) and the [reader](markdown.md), and it opens your editor when you want to change a file.

## Open a file in your editor

| Where you are | Key |
|---------------|-----|
| In the viewer, the folder list, or the reader | `e`. The file opens at the chosen line. |
| In quick open or the search | `Ctrl+E` instead of `Enter` |
| In the palette | "Files: Edit a file in your editor" |
| In the shell | `hopen --edit FILE:LINE`, or `hopen --edit` to choose a file |

## Choose the editor

herdspace uses the first of these that is set:

1. `HOPEN_EDITOR`, for herdspace only.
2. The choice that `herdspace editor COMMAND` saved.
3. `$VISUAL`.
4. `$EDITOR`.
5. `nano`, or `vi` if the machine has no `nano`.

To choose, run:

```bash
herdspace editor nvim
```

`herdspace editor` shows the editor in use and where the choice comes from. `herdspace editor default` forgets the choice. The palette action is "herdspace: Choose the editor that herdspace opens for editing". The choice never changes `$EDITOR` of your shell.

herdspace gives the line to `nvim`, `vim`, `vi`, `nano`, `hx`, `micro`, and `code`. Another editor gets the file with no line.

## Go further

- [Edit a file](../files.md#edit-a-file): the order of the choice and the line formats.
- [Why a viewer and not an editor](../files.md#why-a-viewer-and-not-an-editor)
- [Remove the Neovim of an older herdspace](../setup.md#remove-the-neovim-of-an-older-herdspace)
