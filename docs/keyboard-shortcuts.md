# Keyboard shortcuts

Scope: the keys that the client setup changes, what each key does with herdspace, and how to keep the keys of your terminal.

By default, the client setup changes some keys of Ghostty and macOS. With the change, Herdr and your editor use the keys of a code editor, for example `Cmd+T` for a new tab. The setup for one machine as both makes the same change.

## The keys that change

| Mac | Linux | Before, in Ghostty or macOS | With herdspace |
|-----|-------|-----------------------------|----------------|
| `Cmd+T` | `Ctrl+Shift+T` | Ghostty: a new Ghostty tab | Herdr: a new tab |
| `Cmd+W` | `Ctrl+Shift+W` | Ghostty: close the terminal | Herdr: close the tab |
| `Cmd+K` | `Ctrl+Shift+K` | Ghostty, on a Mac: clear the screen | Herdr: go to any workspace, tab, or agent |
| `Cmd+E` | `Ctrl+Shift+E` | Ghostty: search for the selected text on a Mac, or split down on Linux | Your editor: for example, go to the file tree. On a Mac, Ghostty still searches when you select text in Ghostty. |
| `Cmd+Shift+G` | `Ctrl+Shift+G` | Ghostty, on a Mac: go to the previous search result | Herdr: open lazygit over the pane. On a Mac, Ghostty still uses it while its search is open. |
| `Cmd+J` | `Ctrl+Shift+J` | Ghostty: scroll to the selection on a Mac, or write the screen to a file and paste its path on Linux | Herdr: show or hide the terminal below the editor (`hopen --terminal`). On a Mac, Ghostty still uses it when you select text in Ghostty. On Linux, `Ctrl+Alt+Shift+J` keeps the Ghostty action. |
| `Cmd+B` | `Ctrl+Shift+B` | Ghostty: nothing | Herdr: show, focus, or hide the project tree on the left (`hopen --tree`) |
| `Cmd+O` | | Ghostty: nothing. On Linux, `Ctrl+O` stays with the shell and Neovim, so use the prefix. | Herdr: open a file, a folder, or a workspace (`hopen --open`) |
| `Cmd+Shift+O` | `Ctrl+Shift+O` | Ghostty, on Linux: split the terminal on the right | Herdr: quick open a folder (`hopen --quick-folder`). On Linux, `Ctrl+Alt+Shift+O` keeps the Ghostty split. |
| `Cmd+P` | | Ghostty: nothing | Herdr: quick open, a file in the viewer. On Linux, use `Alt+Space`, then `F`, because `Ctrl+P` stays with the shell and the editors. |
| `Cmd+Shift+P` | `Ctrl+Shift+P` | Ghostty: the command palette of Ghostty | Herdr: the command palette of `hopen` |
| | `Ctrl+Shift+F` | Ghostty: search | Your editor: search the project |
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
