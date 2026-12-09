# From VS Code

Scope: find the herdspace command or key for each VS Code action that you use.

herdspace brings these actions into one terminal, next to your agents, so that you follow them with no second app. Herdr holds the terminals, `hopen` opens your projects, and the viewer of `hopen` shows the code. Your own editor changes it. Most VS Code actions have a match. The tables list them. On Linux, use `Ctrl+Shift` in place of `Cmd`, except where the table gives another key. In every program of `hopen`, `F1` shows its keys. The [keyboard shortcuts page](keyboard-shortcuts.md#where-a-key-works) lists every key.

Some keys are the same as in VS Code: `Cmd+P` (quick open), `Cmd+Shift+P` (the command palette), `Cmd+O` (open), `Cmd+B` (the sidebar, here the project tree), `Cmd+J` (the terminal panel), and `Cmd+W` (close the tab).

## Projects and files

| In VS Code | In herdspace |
|------------|--------------|
| A multi-root workspace file | A `herdspace.toml` list, opened with `hopen my-projects`. `hopen` also reads your `.code-workspace` file. See the [hopen guide](hopen.md). |
| Open a folder (`code .`) | `hopen .` |
| Recent workspaces | `hopen` with no name shows a menu of your lists. `z` and `zi` jump to the folders that you used. |
| File > Open, Open Folder, Open Workspace from File, and Open Recent (`Cmd+O`) | `Cmd+O` in Herdr, or `Alt+Space`, then `Shift+O` on Linux: one picker for a file, a folder, and a `herdspace.toml` or `.code-workspace` file, with the recent ones first. See [Open a file, a folder, or a workspace](hopen.md#open-a-file-a-folder-or-a-workspace). |
| Quick Open (`Cmd+P`) | `Cmd+P` in Herdr, or `Alt+Space`, then `F` on Linux. The file opens in the viewer, in the focused shell or in a new split on the right, with the focus on it. `Ctrl+E` opens it in your editor. In the shell, `ff`. |
| Search in files (`Cmd+Shift+F`) | `fif TEXT` in the shell, or the palette action "Files: Search in the files". In the viewer, `/` searches the file. |
| The Explorer, as a read-only tree with the git status | The project tree, `Cmd+B`. See [The project tree](files.md#the-project-tree). |
| The preview tab (a single click on a file) | `Enter` on a file of the tree shows it in one reused viewer pane. `p` keeps the file in its own pane, as a double click keeps a tab. |
| Switch the editor tab (`Ctrl+Tab`) | `Ctrl+Left` and `Ctrl+Right` go to the previous and the next tab. `Cmd+K` goes to any workspace, tab, or agent. |
| Go back (`Ctrl+-`) | `Backspace` or `Alt+Left` in the viewer and the reader. `Alt+Right` goes forward. |
| The command palette (`Cmd+Shift+P`) | `Cmd+Shift+P` in Herdr opens the palette of `hopen`. See [The command palette](hopen.md#the-command-palette). |

## Read and move in a file

The viewer (`hopen --view FILE`) is read-only. Quick open (`Cmd+P`) and the project tree open it. The reader (`hopen --read FILE`) shows a Markdown file rendered.

| In VS Code | In herdspace |
|------------|--------------|
| Find in the file (`Cmd+F`) | `/` searches forward and `?` searches backward. `n` and `N` go to the next and the previous match. `Esc` clears the search. |
| Go to Line (`Ctrl+G`) | `:` or `Ctrl+G`, then the number. `$` is the last line. |
| Go to Symbol in File (`Cmd+Shift+O`) | `gs` lists the symbols (functions, classes, and headings) and filters while you type. `]]` and `[[` go to the next and the previous symbol. Here `Cmd+Shift+O` is quick open for folders. |
| The Outline view | `go` shows a pane of the symbols at the right and marks the symbol of your place. `Tab` moves the focus into it. |
| Breadcrumbs | The path at the top of the viewer, the folder view, and the reader. A click on a folder of the path shows that folder in the folder view. `hopen --breadcrumbs off` hides it. |
| Folding (`Cmd+Option+[` and `]`) | `zc` closes the fold at your place, `zo` opens it, and `za` toggles it. `zM` closes all folds, and `zR` opens all folds. |
| Copy Path, Copy Relative Path | `yp` and `yP` |
| Copy the path with the line number | `yl` and `yL` copy `path:line`. |
| Select, and copy | Drag with the mouse and let go, or press `v`, move with `j` and `k`, and press `y`. `yy` copies the chosen line. |
| The diff colors of the editor | `D` in the viewer. See [Git and agents](#git-and-agents). |
| The color theme | `herdspace mode` (light or dark) and `herdspace theme`. The palette action "Layout: Choose the syntax colors of the viewer" offers a second style, and "Layout: Choose the colors of the viewer, the folder view, the tree, and the reader" the theme. |
| The file icon theme | `hopen --icons`, or the palette action "Layout: Show or hide the file icons of the tree, the folder view, and quick open" |
| Markdown preview (`Cmd+Shift+V`) | The reader. `m` switches between the rendered Markdown and its source in the viewer. |
| Reload after a change on disk | The viewer sees the change itself and keeps your place. `r` loads the file again. |
| Split the editor | `Alt+Space`, then `V` or `-` splits the pane. See [Panes and layout](layout.md#panes). |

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
| The changes in the gutter, and the inline diff | In the viewer, a bar in the gutter marks each change, and the lines that git removed show in red. `D` goes through three modes: the full diff, the colors only, and the bar only. `]` and `[` go to the next and the previous change, as Go to Next Change does. `c` switches between the changes since the last commit and the changes that are not staged. |
| Git blame (the GitLens line annotation) | `gb` in the viewer shows the author, the age, and the subject of the commit after the chosen line. `gB` shows the whole commit of the line. |
| The files that a branch changed | `b` in the project tree shows the files that changed against the default branch. `d` shows the git diff of a file in a pane on the right. |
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
