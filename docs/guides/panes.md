# Working with panes, tabs, and layouts

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: split a tab into panes, move between panes and tabs, swap, resize, and zoom panes, choose where a program opens, and use a template.

Herdr holds workspaces, a workspace holds tabs, and a tab holds panes. Each pane runs one program. Most Herdr keys start with the prefix, `Alt+Space` (Option+Space on a Mac). Press it, release it, and then press the next key.

## Split and move

| Job | Keys |
|-----|------|
| Split right, or split down | `Alt+Space`, `v` or `-` |
| Go to the pane on the left, below, above, or right | `Alt+Space`, `h`, `j`, `k`, `l` (or click the pane) |
| Swap the pane with its neighbor | `Alt+Space`, `Shift+h`, `Shift+j`, `Shift+k`, `Shift+l` |
| Zoom the pane to the whole tab, and back | `Alt+Space`, `z` |
| Resize | Drag the border, or `Alt+Space`, `r` |
| Close the pane | `Alt+Space`, `x` |

![Split a pane and move between panes](../media/split-panes.gif)

![Move panes: swap a pane with its neighbor](../media/move-panes.gif)

## Use tabs and workspaces

| Job | Keys |
|-----|------|
| New tab | `Cmd+T` on a Mac, `Ctrl+Shift+T` on Linux, or `Alt+Space`, `c` |
| Next, or previous tab | `Alt+Space`, `n` or `p` |
| Go to tab 1 to 9 | `Alt+Space`, `1` to `9` |
| Go to any workspace, tab, or agent | `Cmd+K` on a Mac, `Ctrl+Shift+K` on Linux |

## Show or hide a terminal and a tree

`Cmd+J` (Linux: `Ctrl+Shift+J`) shows or hides a terminal below the current pane, like the terminal panel of VS Code. The shell keeps running while it is hidden. `Cmd+B` (Linux: `Ctrl+Shift+B`) shows or hides the [project tree](folders.md).

## Choose where a program opens

In the palette and in quick open, press `Ctrl+V` instead of `Enter` to open the result in a pane on the right, `Alt+V` on the left, `Ctrl+S` below, `Alt+S` above, or `Ctrl+T` in a new tab.

## Use a template

A template splits a workspace into named panes and starts a program in each. herdspace has `plain` (the default), `code`, `agent`, `grid`, and `review`.

1. Run `hopen --templates` to see them.
2. Open a new tab, so that it has one pane.
3. Run `hopen --apply review`. The tab splits with that template.

![Use a template in a new tab](../media/apply-template.gif)

To use a template for each new project of a list, run `hopen my-projects --template code`, or set `template` in the list. A template does not start an agent. It starts a shell in the agent pane.

## Go further

- [Panes and layout](../layout.md): the key tables, text size, and copy mode.
- [Move around](../navigation.md): workspaces, tabs, the Goto picker, and the mouse.
- [Templates and panes](../templates.md): each template, and how to write your own.
- [Choose where a program opens](../hopen.md#choose-where-a-program-opens)
