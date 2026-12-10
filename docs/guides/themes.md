# Working with themes and looks

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: choose the light or dark mode, the theme, the accent color, the colors of the viewer, the syntax style, and the small display settings.

## Choose the light or dark mode, the theme, and the accent color

Open the palette (`Cmd+Shift+P` on a Mac, `Ctrl+Shift+P` on Linux), and choose one of these actions:

| Action | Command |
|--------|---------|
| "herdspace: Change the light or dark mode" | `herdspace mode auto`, `light`, or `dark` |
| "herdspace: Change the Herdr theme" | `herdspace theme nord` |
| "herdspace: Change the Herdr accent color" | `herdspace color pink` |

The `auto` mode follows the light or dark mode of the computer that you type on. The commands save the choice, so an update keeps it. Do not edit these values in the Herdr configuration by hand.

## Choose the colors of the viewer

The viewer, the folder list, the tree, and the reader follow the theme of Herdr. To use another theme in them, run this command, or use the palette action "Layout: Choose the colors of the viewer, the folder view, the tree, and the reader".

```bash
hopen --theme gruvbox
```

`hopen --theme herdr` follows Herdr again.

## Choose the syntax style

The style `herdspace` uses the colors of your theme. The style `neovim` looks like Neovim with LazyVim, and needs no Neovim. The style `lazygit` looks like lazygit: a frame around each pane, a blue chosen row, and git codes before the names. Choose with "Layout: Choose the syntax colors of the viewer", or run `hopen --syntax-style lazygit`. `hopen --background auto`, `on`, or `off` chooses whether the screens paint their background.

![The viewer in the Neovim style](../media/viewer-style-neovim.png)

## Small display settings

| Setting | Command |
|---------|---------|
| How the viewer shows git changes: `full`, `colors`, or `strip` | `hopen --diff full` (or `D` in the viewer) |
| The file icons: `on`, `off`, or `auto` | `hopen --icons off` |
| The path at the top: `on` or `off` | `hopen --breadcrumbs off` |
| How many lines the viewer scrolls past the end | `hopen --scroll-past 5` |

Each one has an action in the Layout group of the palette. The text size belongs to Ghostty: `Cmd+=`, `Cmd+-`, and `Cmd+0` on a Mac, and `Ctrl+=`, `Ctrl+-`, and `Ctrl+0` on Linux.

## Go further

- [Theme and colors](../look.md): the modes, the themes, the colors, and what stays after an update.
- [The Neovim style](../files.md#the-neovim-style)
- [The lazygit style](../files.md#the-lazygit-style)
- [File icons](../files.md#file-icons)
- [Change the text size](../layout.md#change-the-text-size)
