# Working with tools in panes and popups

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: open lazydocker, btop, ncdu, and the GPU view from the palette, choose where they open, and add or remove the optional tools.

These tools show what the machine and its containers do while your agents work. Each one opens from the command palette, in a popup or in a pane.

## Open a tool

1. Open the palette (`Cmd+Shift+P` on a Mac, `Ctrl+Shift+P` on Linux).
2. Type the name of the tool, and press `Enter`.
3. A short menu asks where it opens: the popup, a new pane on any side, or a new tab. The last choice comes first, so `Enter` keeps it.
4. Quit the tool with its own key (`q` in most). In a popup, `Enter` then closes it, and `Esc` goes back to the palette.

| Tool | Palette action | Needs |
|------|----------------|-------|
| lazydocker | "Docker: Open lazydocker, a terminal UI for Docker" | `docker` and `lazydocker` |
| btop | "System: Open btop, a live view of the machine" | `btop` |
| ncdu | "System: Explore the disk use here, with ncdu (read-only)" (also for your home folder or the whole disk) | `ncdu` |
| nvidia-smi | "System: Show the GPU use" and "System: Watch the GPU live" | An NVIDIA GPU, on Linux |

![lazydocker in the popup of the palette](../media/lazydocker.png)

![btop in the popup of the palette](../media/btop.png)

![ncdu in the popup of the palette, read-only](../media/ncdu.png)

The Docker and System groups also have views that only read, for example the containers, the logs, the disk space, and the memory. Type `docker` or `system` in the palette to see them. ncdu can delete a file with `d` in the action "System: Free space here with ncdu", after a question.

## Add or remove a tool

On a server, run `herdspace add` to see the optional tools: lazydocker, btop, ncdu, and mermaid-cli. Add one with `herdspace add btop`, and remove one that herdspace added with `herdspace remove btop`. The palette has the actions "herdspace: Add a tool: lazydocker, btop, ncdu, or mermaid-cli" and "herdspace: Remove a tool that herdspace added".

## Go further

- [The Docker group](../hopen.md#docker) and [the System group](../hopen.md#system): every action and its command.
- [Choose where a program opens](../hopen.md#choose-where-a-program-opens)
- [Optional tools](../setup.md#optional-tools)
