# From VS Code

Scope: find the herdspace command or key for each VS Code action that you use.

herdspace brings these actions into one terminal, next to your agents, so that you follow them with no second app. Herdr holds the terminals, `hopen` opens your projects, and the viewer of `hopen` shows the code. Your own editor changes it. Most VS Code actions have a match. This table lists them. On Linux, use `Ctrl+Shift` in place of `Cmd+Shift`.

## Projects and files

| In VS Code | In herdspace |
|------------|--------------|
| A multi-root workspace file | A `herdspace.toml` list, opened with `hopen my-projects`. `hopen` also reads your `.code-workspace` file. See the [hopen guide](hopen.md). |
| Open a folder (`code .`) | `hopen .` |
| Recent workspaces | `hopen` with no name shows a menu of your lists. `z` and `zi` jump to the folders that you used. |
| File > Open, Open Folder, Open Workspace from File, and Open Recent (`Cmd+O`) | `Cmd+O` in Herdr, or `Alt+Space`, then `Shift+O` on Linux: one picker for a file, a folder, and a `herdspace.toml` or `.code-workspace` file, with the recent ones first. See [Open a file, a folder, or a workspace](hopen.md#open-a-file-a-folder-or-a-workspace). |
| Quick Open (`Cmd+P`) | `Cmd+P` in Herdr, or `Alt+Space`, then `F` on Linux. The file opens in the viewer, in the focused shell or in a new split on the right, with the focus on it. `Ctrl+E` opens it in your editor. In the shell, `ff`. |
| Search in files (`Cmd+Shift+F`) | `fif TEXT` in the shell, or the palette action "Files: Search in the files". In the viewer, `/` searches the file. |
| The Explorer | The project tree, `Cmd+B`. See [The project tree](files.md#the-project-tree). |
| The command palette (`Cmd+Shift+P`) | `Cmd+Shift+P` in Herdr opens the palette of `hopen`. See [The command palette](hopen.md#the-command-palette). |

## Run and test

| In VS Code | In herdspace |
|------------|--------------|
| Tasks (`tasks.json`) | `tasks` in a list, run with `hopen --task test`. See [Tasks](hopen.md#tasks). |
| A task that runs at the start | `on_open` in a list |
| Environment values and a `.env` file | `env` and `env_file` in a list |
| The terminal panel | `Cmd+J` (Linux: `Ctrl+Shift+J`) shows or hides a terminal below the editor, with `hopen --terminal`. Its shell keeps running while it is hidden. The [Panes and layout page](layout.md#panes) has the keys to split a pane. |
| The Explorer, as a read-only tree | `Cmd+B` (Linux: `Ctrl+Shift+B`) shows, focuses, or hides a project tree on the left, with the git status of each file, with `hopen --tree`. See [The project tree](files.md#the-project-tree). |
| The Ports view | `hopen --ports` |

## Git and agents

| In VS Code | In herdspace |
|------------|--------------|
| Source Control | lazygit. `Cmd+Shift+G` opens it over the pane. |
| Review the changes of an agent | The `review` template: lazygit and the folder view side by side. Run `hopen --apply review` in a new tab. |
| A branch for each task | A git worktree for each agent. See [One worktree for each agent](git.md#one-worktree-for-each-agent). |
| Notifications | The sidebar of Herdr marks each agent that waits for you, and each agent that is done. |

## Edit with VS Code

The viewer only reads. To change a file, press `e` in the viewer, or `Ctrl+E` in quick open, and herdspace opens your editor. To make that editor VS Code, run this command on the server:

```bash
herdspace editor "code --wait"
```

herdspace then opens `code --wait --goto FILE:LINE`. The choice is for herdspace only, and it does not change `$EDITOR` of your shell. See [Edit a file](files.md#edit-a-file) for the order that herdspace uses, and for other editors.

## Keys and settings

| In VS Code | In herdspace |
|------------|--------------|
| Keyboard shortcuts | The [keyboard shortcuts guide](keyboard-shortcuts.md), and the [cheat sheet](cheat-sheet.md) |
| Settings | The configuration of Herdr is `~/.config/herdr/config.toml`. The editor that herdspace opens is `herdspace editor`. |
| Settings Sync | Run the setup on each machine. It writes the same configuration on each machine. |
