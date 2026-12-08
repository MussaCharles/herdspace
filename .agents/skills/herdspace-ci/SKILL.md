---
name: herdspace-ci
description: Change the GitHub Actions workflows or the GitHub settings of the herdspace repository, or find the cause of a failed CI job. Use when you edit .github/workflows/, .github/dependabot.yml, or tools/repo-settings.sh, rename a CI job, or read the log of a failed run.
---

# Change CI and the repository settings

The [CI guide](../../../docs/ci.md) lists the workflows and the jobs. The [repository settings guide](../../../docs/repository-settings.md) lists each GitHub setting and its reason. This skill is the view of a person who changes them.

## Change a workflow

1. Follow the security rules in the CI guide: `permissions: contents: read`, `persist-credentials: false`, values from an event through `env`, no `pull_request_target`, and no secrets.
2. Pin each action to a full commit SHA, with the version in a comment. The repository refuses an action that is not pinned, or that GitHub did not make. To find the SHA of a tag:

   ```bash
   gh api repos/actions/checkout/git/ref/tags/v7.0.1 -q .object.sha
   ```

   If the answer has the type `tag`, not `commit`, read that tag object for its commit.
3. If you rename a job of `ci.yml`, or change its matrix, change the names in `CHECKS` in `tools/repo-settings.sh` in the same pull request. A matrix job has the values in its name, for example "Linux server (ubuntu-24.04, debian:12)". Merge the other open pull requests first. Then run `tools/repo-settings.sh --apply` from the branch, before the merge. A required check with an old name never passes, and a pull request that waits for it cannot merge.
4. A workflow file must be on `main` before `gh workflow run` can start it. After that, `--ref <branch>` runs the version of a branch.

## Docs-only pull requests

For a pull request that changes only Markdown files, `docs/`, or `LICENSE`, `tools/ci-changes.sh` gives `code=false`. Each step of the long jobs has `if: needs.changes.outputs.code == 'true'`. If you add a step to a long job, add that `if:` too. Do not skip a whole job with `if:`: a skipped matrix job reports its name with the expression unresolved, and the required check never matches. If a new kind of file can change only docs, add it to the pattern in `tools/ci-changes.sh` and to `tests/test-ci-changes.sh`.

## The tree-sitter build workflow

`.github/workflows/tree-sitter.yml` runs for a pull request only when the build files change (`tools/tree-sitter-cli.version`, `tools/build-tree-sitter.sh`, `tests/test-tree-sitter-binary.sh`, or the workflow itself). It has `id-token: write` and `attestations: write` for the build attestation, and it skips the attestation for a pull request from a fork. The build is not reproducible byte for byte, so the checksums in `tools/versions.tsv` are those of the file that `tools/publish-tree-sitter.sh` took from one run. A later push that changes a watched file makes a new run with new bytes. The `herdspace-bootstrap` skill ("The tree-sitter pin") has the steps. The job names of this workflow are not required checks, so it needs no change in `tools/repo-settings.sh`. Debian 12 in the job "Linux server" runs `FULL=1`: that run installs the Neovim language tools from the network, so a failure of Mason or npm there is not always a bug of the change. Read the log of the step before you run it again.

## A workflow that writes

Only `pins.yml` has a write permission: `issues: write`, to open or update its issue. It runs on a schedule and by hand, never for a pull request, so code from a fork never runs with that token. Keep it that way.

## Read a failed job

`gh run view --log-failed` answers only after the whole run ends. To read one job while the others still run:

```bash
gh api repos/MussaCharles/herdspace/actions/jobs/<job-id>/logs --allow-escape-sequences
```

The job IDs are in `gh run view <run-id> --json jobs`. Each Linux server job also uploads its full setup logs from `tests/.work/*.log` as the artifact `linux-server-logs-<runner>-<index>`, kept 14 days. Get them with `gh run download <run-id> -n <name>`. The step needs `include-hidden-files: true`, because `actions/upload-artifact` skips hidden folders such as `tests/.work`. Remove the color codes with `sed 's/\x1b\[[0-9;]*m//g'` before you search the log.

A new push to the branch of a pull request cancels the run that still goes. If you want the result of the slow jobs, commit the next fix, but push it after the run ends.

## Causes of CI failures before

Each of these made a job fail one time:

- A test that passes on your machine and fails on a runner can depend on your machine. A test once needed `rg`, and another needed a Ghostty terminal description in `~/.terminfo`. Make the test create what it needs: a stub program, or a description made from `xterm-256color`.
- systemd in a Docker container did not start on an Ubuntu runner with the cgroups of the host. Use `--cgroupns=private`, with no mount of `/sys/fs/cgroup`. Wait for `systemctl is-system-running` to answer `running` or `degraded`, and try `loginctl enable-linger` again until the login manager answers.
- The pitfalls of the tests themselves are in the `herdspace-test` skill. Read them too.
- A client test once lost its Ghostty window on a runner, and the next commands waited until the job stopped at 60 minutes. Give a step that can hang its own `timeout-minutes`, below the limit of the job, and give the test itself time limits.
- "List of older file versions" failed after `tools/known-hashes.sh` said "up to date" in a second clone. That clone had no tag of the last release, so the tool wrote an old list. Run `git fetch --tags origin` before `tools/known-hashes.sh`.
- `apt-get` failed with "File has unexpected size ... Mirror sync in progress?". The Ubuntu mirror was in a sync. Run the failed jobs again.
- `apt-get` in the zsh 5.8 job (`ubuntu:22.04`) failed with "Could not connect to archive.ubuntu.com:80" and then "Package 'zsh' has no installation candidate". The Ubuntu servers were down, and `curl http://archive.ubuntu.com/ubuntu/dists/jammy/InRelease` timed out on other machines too. Wait 10 minutes, and run the failed jobs again.
- `tests/test-idempotent.sh` failed once on an arm64 runner: the setup took 192 seconds where others took 42 to 53, the complete run took 24 seconds against a limit of 20, and the questions never came within 16 seconds. A test must not type its answer at a fixed time. `tests/pty_run.py` sends it when `PTY_SEND_ON` shows. Read the times of the other runners in the same run before you pick a limit.
- A check failed only on the arm64 runners, which are slower. A wait in the test was too short, or two steps raced. The `herdspace-test` skill says how to test with a slow container.
- A macOS runner has Homebrew and many tools already. It is not a clean Mac, and it has no screen. The real key test runs only in the Linux client test.
- On the macOS runner, the editor checks of `tests/verify-server.sh` once found no result: Neovim did not write its JSON file within the 12 seconds of `tests/pty_run.py`. The checks start only `nvim`, and a run again passed. It happened again on the Debian 12 jobs of a pull request, on amd64 and arm64, with the quick open checks after it on arm64. Pull request #317 for issue #316 gave them a limit of 40 seconds. If they fail again, run the failed jobs again once, and do not merge on a second failure with no cause.

## Change a repository setting

1. Change `tools/repo-settings.sh` and `docs/repository-settings.md` in one pull request.
2. After the merge, apply the settings with an account that has admin access:

   ```bash
   tools/repo-settings.sh --apply
   ```

3. Make sure that `tools/repo-settings.sh --check` answers "The settings match."

Do not change a setting only in the web page of GitHub. The next `--apply` puts the value of the script back.

## Update the branch of a pull request

If `main` changed and the branch has a conflict, merge `main` into the branch, fix the conflict, and push. Do not rebase a pushed branch and push it with `--force`: the history of the pull request changes, and an agent can be refused the force push. Two pull requests that change the same file, for example `ci.yml`, merge one after the other, with `main` merged into the second.

## Merge a pull request

Only the repository admin role can merge, through the bypass of "main: who can merge". Wait until every CI job is done and passed, then merge with `--admin`. Right after a push, the main CI workflow can still be queued, so only the CodeQL checks show, and `gh pr checks --watch` can return at once. Wait until every required check is listed and none is pending. Else the merge fails with "Repository rule violations found".

```bash
gh pr merge <number> --repo MussaCharles/herdspace --merge --admin --delete-branch
```

Before the merge, make sure that the pull request names each issue that it fixes, with `Closes #N` in its description:

```bash
gh pr view <number> --json closingIssuesReferences -q '[.closingIssuesReferences[].number]'
```

GitHub also closes an issue when a commit message on main says `Closes #N`, `Fixes #N`, or `Resolves #N`, even in a sentence that says the opposite. A commit once closed issue #316 that way, and another one almost closed the release issue. Write these words in a commit message only for an issue that the commit fixes. If a pushed commit has them by mistake, do not force-push. Close the pull request, and open a new one with a clean commit.

After the merge, make sure that each of those issues is closed. Tick the issue in its tracking issue, if it has one.

Without `--admin`, `gh` answers "the base branch policy prohibits the merge", also after CI passes. `--admin` does not skip the CI checks, because nobody can bypass that ruleset. An agent with no admin access opens the pull request, and the owner merges it.

## Rules

- Do not turn off a required check or a ruleset to merge a pull request. Fix the cause.
- Do not add a self-hosted runner. A pull request from a fork can run code on it.
- Do not give a workflow write access to the repository, unless a job needs it and the pull request says why.
