# Install herdspace

These instructions are for a coding agent that installs herdspace for a person. Follow the steps in order. Do not clone the repository. Every command downloads a release.

Herdr runs coding agents, and herdspace helps a person stay in the loop with them from one terminal. It sets up Herdr and its tools on a machine: a command palette, quick open and search, project templates, Neovim, and lazygit. It opens projects in Herdr. It has two parts: the setup script `bootstrap.sh`, and the project opener `hopen`, which the server setup installs. It uses two machines. The server machine runs Herdr, the projects, and the agents. The client machine is the machine that the person uses, and it connects to the server machine with SSH.

All commands use the newest release, from this address:

```text
https://github.com/MussaCharles/herdspace/releases/latest/download
```

If the person asks for a specific release, add `--version <tag>` to each `bootstrap.sh` command.

## 1. Find the task

If the person did not say it, ask which of these four tasks they want on this machine:

| Task | Use when | It runs |
|------|----------|---------|
| `server` | This machine is the server machine. It will run Herdr and the projects. | `bootstrap.sh server` |
| `client` | This machine is the client machine. The person connects from it to a server machine. The client gets no `hopen`, because `hopen` runs on the server. | `bootstrap.sh client` |
| `both` | This one machine is the server machine and the client machine. The person uses Herdr on it, with no SSH. | `bootstrap.sh both` |
| `hopen` | This machine has Herdr already. The person wants only the `hopen` command and its templates. | `install.sh`, not `bootstrap.sh` |

The `client` setup needs no server and connects to none. To connect after the setup, the person needs the SSH name of a server, for example `my-server`. An address such as `me@203.0.113.10` also works.

## 2. Make sure that the system is supported

Run `uname -s`. herdspace supports macOS, Debian, Ubuntu, and Windows with WSL. On Windows, work inside WSL. On another system, stop and tell the person.

For `hopen`, make sure that `herdr`, `curl`, and Python 3.11 or later are installed. Run `herdr --version` and `python3 --version`. If one is missing, tell the person and stop. `herdr` is the terminal program, from `curl -fsSL https://herdr.dev/install.sh | sh` or `brew install herdr`. The Herdr app (`herdr-app`, `hc`) is a different program, and `hopen` does not work with it.

## 3. Install only hopen

Do this step only for the `hopen` task. Then go to step 7.

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/install.sh | bash
```

## 4. Make sure that SSH works (client only)

The client setup does not need this step, and it runs without a server. Do this step only if the person names a server to connect to. For each server, run:

```bash
ssh -o BatchMode=yes -o ConnectTimeout=5 my-server true && echo ok
```

If the command does not print `ok`, the server needs an SSH key. Follow [Connect to the server with SSH](https://github.com/MussaCharles/herdspace/blob/main/docs/ssh.md):

- Before you change `~/.ssh/config`, ask the person.
- `ssh-copy-id` asks for the password of the server. Give the command to the person, and ask them to run it in their own terminal.

If a server still fails, tell the person and leave it out.

## 5. Look before you change

Run the setup with `--check`. It changes nothing. For `server`:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- server --check
```

For `client`:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- client --check
```

For `both`, use this command. Do not run `server` and then `client` on one machine. Each one undoes a part of the other.

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- both --check
```

Show the output to the person, and tell them what a run changes:

- The first step, Prerequisites, lists what the setup needs before it starts. A necessary item that is missing shows `[todo]`. An optional item that is missing shows `(optional)`. Ask the person which optional items to install.
- A line with `[todo]` is a part that the setup adds.
- A line with `[diff]` is a file that is different from the herdspace version. Ask the person if the setup can replace these files. The setup keeps a backup of each file that it replaces.
- On Linux, the setup makes zsh the login shell.
- On a client or `both`, the setup changes some keys of Ghostty and macOS, so that Herdr and Neovim use the keys of a code editor. On a Mac, this includes four Mission Control shortcuts and the Option key. Ask the person which keys they want. The setup also asks about the keys at a terminal, before it changes any key. To keep every key, add `--keep-terminal-keys`. To keep the look of Ghostty, add `--keep-terminal-look`. To keep only the Mission Control shortcuts, add `--skip-mission-control`. The list of keys is at `https://github.com/MussaCharles/herdspace/blob/main/docs/keyboard-shortcuts.md`.

Wait until the person agrees.

## 6. Run the setup

Run the same command as in step 5, without `--check`. Add `--yes`, so that the setup installs the missing prerequisites with no question. Then add one of these options from the answer of the person:

- `--replace-all`: replace each `[diff]` file, with a backup.
- `--keep-existing`: add only what is missing, and change no existing file.

When you run the setup, it cannot ask questions. For that reason, one of these options is necessary. With no terminal, the setup installs only the prerequisites that need no password, and it prints a command for each of the others. Homebrew or `sudo` can also ask for a password later. If that happens, stop, give the full command to the person, and ask them to run it in their own terminal. Then run the setup again.

To update a machine that has herdspace 0.8.0 or later, run `herdspace update --yes` with the same `--replace-all` or `--keep-existing` option. It uses the role and the options of the last setup. If the latest release is already installed, it changes nothing. To run the setup again anyway, add `--force`.

On Linux, when zsh is the login shell, the setup can find `export` lines that are only in `~/.bashrc` or `~/.bash_profile`. With no terminal, it only names the variables, and it changes nothing. Tell the person the names, and point them to `https://github.com/MussaCharles/herdspace/blob/main/docs/setup.md#exports-from-your-bash-files`. Do not open or print those files, because they can hold tokens.

## 7. Make sure that it works

- `server` or `both`: run `herdr --version` and `hopen --version`. Then run the command of step 5 again. It must show no `[todo]` line.
- `client`: run the command of step 5 again. It must show no `[todo]` line. The client setup needs no server, so nothing on a server needs a check.
- `hopen`: run `hopen --version` and `hopen --templates`.

Tell the person what changed, and where the backups are. You cannot press keys in the terminal of the person. For a client or `both`, ask the person to do these steps:

1. Quit Ghostty and start it again, so that the new keys and look load.
2. For a client, connect with `ssh my-server`. Then run `herdr`.
3. Press `Cmd+T` on a Mac, or `Ctrl+Shift+T` on Linux, to open a tab.
4. In a Ghostty window with no Herdr, press `Cmd+Option+T` on a Mac, or `Ctrl+Alt+Shift+T` on Linux, to open a Ghostty tab.

## Rules

- Do not print the contents of `~/.ssh` or of another secret file.
- Do not edit the files that the setup installs. Run the setup again instead.
- Do not run a command with `sudo` yourself. Ask the person.
- If a step fails, show the error to the person. Do not try other install methods.
