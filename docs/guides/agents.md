# Working with coding agents

[Reference page](../agents.md) · [Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: start coding agents in panes, see what each one is doing, go to the one that needs you, and let tabs get names by themselves.

Herdr runs the agents, and herdspace helps you stay in the loop. herdspace never installs or updates an agent program. You install each one, and then Herdr reads its state.

## Start an agent

1. Open the palette (`Cmd+Shift+P` on a Mac, `Ctrl+Shift+P` on Linux).
2. Type `start`, and choose "Agents: Start claude in a new pane" (or the name of another agent that is installed). A menu asks where the pane opens.
3. Or run the command of the agent, for example `claude`, in any pane.

For a full setup of agents beside each other, use a template. `hopen --apply agent` gives an agent pane on the left and a shell on the right. See [Working with panes, tabs, and layouts](panes.md#use-a-template).

## See the state of each agent

| State | Meaning |
|-------|---------|
| `blocked` | The agent waits for you. |
| `done` | The agent finished, and you did not see the result. |
| `working` | The agent is busy. |
| `idle` | The agent waits for a prompt. |

Herdr shows the state in the sidebar. `herdr agent list` lists the agents, and `herdr agent explain <pane>` says why an agent has its state. The palette action "Agents: Explain the state of an agent" does the same.

## Go to the agent that needs you

Press `Cmd+K` on a Mac or `Ctrl+Shift+K` on Linux. Type `/` to search. Press `b`, `w`, `i`, or `d` to show only blocked, working, idle, or done agents, and `a` to show all. `Enter` goes there. In the palette, "Agents: Go to ..." lists the agents, with the blocked and done ones first.

## Get an exact state with an integration

An integration is a small hook that lets an agent tell Herdr its state, so that Herdr can resume its conversation after a restart. The server setup adds one for each agent that it finds. See them with the palette action "Agents: Show the Herdr integrations" or with `herdr integration status`.

## Tab names

The Auto Title plugin of Herdr names each tab, and a name that you set by hand stays.

## Give each agent its own worktree

So that two agents do not change the same files, press `Alt+Space`, then `Shift+G`. See [Working with git](git.md#give-each-agent-a-worktree).

## Go further

- [Agents](../agents.md): the states, the table of agent programs, and the integrations.
- [Run agents side by side](../tmux.md#run-agents-side-by-side)
- [Ask an agent to do the setup](../agent-setup.md)
