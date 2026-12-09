# Working with updating and removing herdspace

[Reference page](../updating.md) · [Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: see your version, update herdspace, go back to an older release, check what an uninstall changes, and remove herdspace.

## See your version

Run `herdspace --version`. It shows the installed version and the latest release. When a new release exists, your shell also prints one line before the prompt, at most once a day. The palette action is "herdspace: Show the installed and the latest version".

## Update

Run:

```bash
herdspace update
```

It downloads the setup of the latest release, checks its checksum, and runs it with the role and the options of your last setup. If you are on the latest release, it changes nothing. A file that you changed gets a question first. The palette action is "herdspace: Update herdspace".

- To run the setup again anyway, run `herdspace update --force`.
- To install an older release, run `herdspace update --version 0.9.0`. The tag has no `v`.
- To update only `hopen`, use `install.sh`. See [Install only hopen](../hopen.md#install-only-hopen).

## Check a machine

On the machine that you want to check, the setup reports what is done and what is missing, and changes nothing:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- server --check
```

Use `client` or `both` for the other roles.

## Remove herdspace

1. Run `herdspace uninstall --check`. It lists what an uninstall changes, and it changes nothing.
2. Run `herdspace uninstall`. It asks once, and the default answer is no.
3. Add `--remove-packages` only if you want the packages that the setup added to go too.

The uninstall never removes a project, a Herdr session, or Herdr. It keeps a file that you changed, and it names it.

To remove only the Neovim of an older herdspace, run `herdspace remove neovim`.

## Go further

- [Update herdspace](../setup.md#update-herdspace) and [Uninstall herdspace](../setup.md#uninstall-herdspace): every step and option.
- [Back to the state before the setup](../setup.md#back-to-the-state-before-the-setup)
- [Updating](../updating.md): update the tool versions, and make a release (for people who change herdspace).
