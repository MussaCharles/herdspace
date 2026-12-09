# Working with git

[Reference page](../git.md) · [Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: review what an agent changed with the tree, the viewer, and lazygit, commit, and give each agent a worktree.

herdspace helps you review. Three tools show the changes of git, and each one fits a different job.

| Job | Tool |
|-----|------|
| See which files changed | The [project tree](folders.md): colors and letters, and `b` for the branch |
| Read the changes of one file | The [viewer](viewer.md): marks, backgrounds, `]` and `[`, `gb` |
| Stage, commit, push, and see every diff | lazygit |

## Review the changes of a branch

1. Press `Cmd+B` (Linux: `Ctrl+Shift+B`) to open the tree.
2. Press `b` to show only the files that the branch changed, against the default branch.
3. Press `Enter` on a file to read it in the viewer. Press `]` to jump from change to change.
4. Press `d` on a file in the tree to see its diff.

## Use lazygit

Press `Cmd+Shift+G` on a Mac or `Ctrl+Shift+G` on Linux. lazygit opens in a popup over your pane. The palette actions "Git: Git status (lazygit)" and "Git: Open lazygit in a new pane or tab" also open it.

![lazygit in a popup over Herdr](../media/lazygit.png)

| Job | Key |
|-----|-----|
| Show every key | `?` |
| Stage or unstage a file | `Space` |
| Commit | `c` |
| Push | `P` |
| Close | `q` |

## Give each agent a worktree

A worktree is a second checkout of a repository on its own branch. Press `Alt+Space`, then `Shift+G` to make one from the selected workspace, or choose "Git: New worktree for an agent, on a new branch" in the palette. Herdr opens it as a new workspace. `herdr worktree list` lists them.

## Go further

- [Git and worktrees](../git.md): the lazygit keys and the worktree commands.
- [The project tree](../files.md#the-project-tree)
- [Git changes as colors](../files.md#git-changes-as-colors)
