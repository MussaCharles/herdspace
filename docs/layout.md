# Panes and layout

[Documentation index](README.md) · [Cheat sheet](cheat-sheet.md) · [Words](cheat-sheet.md#words)

Scope: split, swap, resize, zoom, and close panes, templates, and scroll, search, and copy in a pane.

## Panes

The [templates guide](templates.md) has short videos of these keys.

An ordinary pane closes with no question, and its program stops.

| Action | Keys |
|--------|------|
| Split right | `alt+space`, `v` |
| Split down | `alt+space`, `-` |
| Go to the pane on the left, below, above, or right | `alt+space`, `h`, `j`, `k`, `l` |
| Swap the pane with the pane on the left, below, above, or right | `alt+space`, `shift+h`, `shift+j`, `shift+k`, `shift+l` |
| Zoom the pane, or return | `alt+space`, `z` |
| Show or hide the terminal below the editor (`hopen --terminal`). A hidden terminal waits in its own tab, and its shell keeps running. | `alt+space`, `t`, or `Cmd+J` (Linux: `Ctrl+Shift+J`) |
| Show, focus, or hide the project tree on the left, with the git status of each file (`hopen --tree`). See [The project tree](files.md#the-project-tree). | `alt+space`, `e`, or `Cmd+B` (Linux: `Ctrl+Shift+B`) |
| Resize mode | `alt+space`, `r` |
| Rename pane | `alt+space`, `shift+p` |
| Close pane | `alt+space`, `x` |

## Change the text size

Ghostty on your computer draws the text, so the text size belongs to Ghostty, not to Herdr. Ghostty takes these keys before Herdr:

| Action | Keys on a Mac | Keys on Linux |
|--------|---------------|---------------|
| Make the text bigger | `Cmd+=` | `Ctrl+=` |
| Make the text smaller | `Cmd+-` | `Ctrl+-` |
| Reset the text size | `Cmd+0` | `Ctrl+0` |

The palette has "Change the text size" in the Layout group. On the Mac that shows Ghostty, it changes the size until you press Esc. It uses the AppleScript support of Ghostty, so it needs Ghostty 1.3 or later. The first time, macOS asks for the Automation permission. Over SSH, the server cannot reach Ghostty, so the action shows the keys.

## Swap panes

A swap moves the focused pane, with its program, to the place of its neighbor. The neighbor moves to the old place. The programs keep running.

| Action | Keys |
|--------|------|
| Swap with the pane on the left | `alt+space`, `shift+h` |
| Swap with the pane below | `alt+space`, `shift+j` |
| Swap with the pane above | `alt+space`, `shift+k` |
| Swap with the pane on the right | `alt+space`, `shift+l` |

The focus moves with the pane. Thus, a second `alt+space`, `shift+h` moves the same pane one more place to the left. When the pane is at the left edge, the key does nothing. To move the pane back, press `alt+space`, `shift+l`.

### Move a pane next to its neighbor

A swap never changes the direction of a stack. Herdr has no key for that, so the palette has actions in the Layout group. Each one acts on the pane that had the focus before the palette opened, and the focus stays on that pane.

| Palette action | Result |
|----------------|--------|
| Layout: Move the pane to the right of its neighbor | The pane goes to the right of its neighbor. |
| Layout: Move the pane to the left of its neighbor | The pane goes to the left of its neighbor. |
| Layout: Move the pane above its neighbor | The pane goes above its neighbor. |
| Layout: Move the pane below its neighbor | The pane goes below its neighbor. |
| Layout: Switch the direction of the stack | Two panes, one above the other, become side by side. Run it again to go back. It needs a tab with exactly two panes. |

With two panes, the neighbor is the other pane. With more panes, the neighbor is the nearest pane on the opposite side (for "right", the nearest pane on the left), or the nearest pane if none is there. The actions use `herdr pane move`, which moves a pane only to the right of or below another pane. For "left" and "above", the neighbor moves onto the focused pane. Herdr does not move a pane inside its own tab, so the pane goes to a new tab first and then back next to the other pane. The pane keeps its program and its text, and the focus stays on it. "Switch the direction of the stack" keeps the order: the top pane goes to the left, and the left pane goes to the top.

Each swap needs the prefix again. The prefix ends after one command. Thus, a `shift+h` with no prefix types `H` in the pane.

`tests/verify-server.sh` presses these keys in a real Herdr client, with three panes in a row, and makes sure that each swap moves the pane.

## Resize and zoom

Drag the border between two panes with the mouse, or press `alt+space`, `r` for the resize mode of Herdr. `alt+space`, `z` zooms the focused pane to the whole tab, and the same keys return.

## Split with a program

The command palette opens a program beside the current pane. Press `Ctrl+V` (right), `Ctrl+S` (below), or `Ctrl+T` (new tab) instead of Enter. See [Choose where a program opens](hopen.md#choose-where-a-program-opens). To split the whole tab with a template, run `hopen --apply NAME`. See the [templates guide](templates.md).

## Scroll, search, and copy

| Action | Keys |
|--------|------|
| Copy a mouse selection | Select, then `Ctrl+C` |
| Open copy mode | `alt+space`, `[` |
| Move in copy mode | `h`, `j`, `k`, `l`, or `PageUp`, `PageDown` |
| Search in copy mode | `/`, then `n` or `N` |
| Start a selection in copy mode | `v` or `Space` |
| Copy in copy mode | `y` or `Enter` |
| Leave copy mode | `q` or `Esc` |
| Open the scrollback in `$EDITOR`. Herdr has `alt+space`, `e` for this, but the herdspace configuration gives that key to the project tree and moves the scrollback to `shift+e`. | `alt+space`, `shift+e` |

## References

- [Herdr documentation](https://herdr.dev/tui/docs/)
- [Herdr keyboard](https://herdr.dev/tui/docs/keyboard/)
- [Herdr CLI reference](https://herdr.dev/tui/docs/cli-reference/)
