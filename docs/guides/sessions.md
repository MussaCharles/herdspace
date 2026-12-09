# Working with sessions

[Reference page](../sessions.md) · [Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: leave a session and return to it, start a named session, work over SSH, and stop or delete a session.

A session is one Herdr server with its workspaces, tabs, and panes. Its programs keep running when you leave. This is why you can start an agent, close the terminal window, and come back later.

## Leave and return

1. Press `Alt+Space`, then `q`. You leave the session, and everything keeps running. Closing the terminal window does the same.
2. Run `herdr` to come back to the default session.
3. For a named session, run `herdr --session my-projects`. `hopen my-projects` also attaches.

`herdr session list` shows the sessions, and `herdr status` shows the state of the server. The palette action "Sessions: Show the sessions" runs the first one.

![A Herdr session with one workspace for each project](../media/herdr-sessions.png)

## Work over SSH

The server machine runs the session. From the client machine, connect with SSH and run the same commands:

```bash
ssh my-server
```

```bash
herdr
```

If the connection drops, the session keeps running. Connect again and run `herdr`. See [Connect to the server with SSH](../ssh.md) to set up `my-server`.

## Open all projects in one session

`hopen my-projects` opens the projects of a list as workspaces of one session. See [Working with workspaces](workspaces.md). `hopen --list` shows every list and its state, and `hopen --all` opens every list.

## Use one session for each window

One session has one popup and one focus for all of its windows. If you need two windows that work on their own, give each window its own list, and run `hopen frontend` in one and `hopen backend` in the other.

## Stop and delete

A stop ends every program in the session, so do not stop a session to leave it.

| Job | Command |
|-----|---------|
| Stop the default session | `herdr server stop` |
| Stop a named session | `herdr session stop my-projects` |
| Delete a stopped named session | `herdr session delete my-projects` |

After a stop, the workspaces, tabs, panes, and folders return as new shells. Running programs do not return.

## Go further

- [Sessions](../sessions.md): the state diagram, and what a reboot does.
- [One session for each window](../sessions.md#one-session-for-each-window)
- [Two monitors](../hopen.md#two-monitors)
- [SSH](../ssh.md)
