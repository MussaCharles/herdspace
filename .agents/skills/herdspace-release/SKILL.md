---
name: herdspace-release
description: Update the herdspace changelog, or build and publish a herdspace release. Use when a change is visible to users, when the person asks for a release, or when you change tools/release.sh.
---

# Changelog and releases

## Update the changelog

`CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Each pull request that a person can see adds a line under `## [Unreleased]`. The line goes below one of these headings: `### Added`, `### Changed`, `### Deprecated`, `### Removed`, `### Fixed`, or `### Security`. Write one sentence for each change, for the person who uses herdspace. Name a file as text, not as a relative link, because the release page cannot open a relative link.

## Tags

A tag is the version alone, with no v in front, for example `0.1.2`. Use [Semantic Versioning](https://semver.org/spec/v2.0.0.html). A tag with a dash, for example `0.2.0-alpha.1`, becomes a pre-release, and `releases/latest` skips it. `tools/release.sh` refuses a tag that does not start with a digit. The script needs `gh`. It reads the repository from `gh repo view`, or from `--repo owner/name`, and it creates the release on `main`.

## Make a release

Follow these steps only when the person asks for a release.

1. In `CHANGELOG.md`, change `## [Unreleased]` to `## [<tag>] - <date>`, and add a new empty `## [Unreleased]` above it. Use the date of today, not the date of the last release. Change the links at the end of the file. Commit the change first. Then run `tools/known-hashes.sh`, and commit `bootstrap/known-hashes.tsv`, so that it holds the `hopen` of the new tag. The script reads the committed `CHANGELOG.md`. A run before the commit misses the new tag, and the CI check "List of older file versions" fails. If the list is not up to date, `--preflight` stops too.
2. Check the docs gate (see the [docs gate](../../../AGENTS.md#the-docs-gate)). Read each `CHANGELOG.md` entry since the last tag. For each one, find its key, flag, command, setting, or default in the reference pages and in the guide of its area in `docs/guides/`, and fix what does not match. The release waits until they match. `tools/release.sh --preflight` runs `tools/check-docs-gate.sh`, which stops when a feature file changed and no reference page or no guide did. The script cannot check the entries, so this step stays manual.
3. Review every skill against the changes since the last tag, as [Review the skills](#review-the-skills) says. Merge the skill changes first.
4. Run all tests. `docs/testing.md` lists them. All tests must pass. `tests/run-upgrade.sh` must pass: an update from each of the last 3 releases, also with no manifest, asks about no file that the test did not change.
5. Merge the change to `main` after every CI check is done and passed. The `herdspace-ci` skill has the merge command, and says how to wait for every check.
6. Build the files:

   ```bash
   tools/release.sh 0.1.2
   ```

7. Show `dist/0.1.2.notes.md` to the person. `tools/release-notes.sh` writes it: a link to the install steps, the changelog section of the tag, and the list of the merged pull requests with their authors. GitHub makes that list with its generate-notes API, from the previous tag of `CHANGELOG.md` to the new tag. The API saves nothing. If the list is missing, `gh` cannot reach GitHub: the script prints a note, and the notes have no list.
8. Run the checks of `--publish` with no publish. They make sure that the commit is the head of `origin/main`, that each CI check of its pull request passed, and that the tag has no release:

   ```bash
   tools/release.sh 0.1.2 --preflight
   ```

   `--preflight` also builds the files and runs the tour on them (`tests/run-release-check.sh --dist dist/<tag> --version <tag> server both hopen`) in Linux containers, and writes `dist/<tag>.tour-ok`. If the tour fails, find the cause and fix it before the tag exists. `--publish` refuses a commit with no passed tour. It needs Docker, and it takes a while, so run it in the background with a log.

9. When the person agrees, publish:

   ```bash
   tools/release.sh 0.1.2 --publish
   ```

The ruleset "release tags" lets only the admin role create a tag, so run `--publish` with the account of the owner. `--publish` signs the tag with the SSH key of `git config user.signingkey`, which must be in `.github/release-signers`. To test this, run `tools/sign-tag.sh --check`. After the publish, `git -c gpg.ssh.allowedSignersFile=.github/release-signers tag -v <tag>` must print `Good "git" signature`, and GitHub shows the tag as Verified. `--publish` runs the checks of `--preflight` first. It also stops if the folder has a change or an untracked file, or if `CHANGELOG.md` has no section for the tag.

## Review the skills

A task can end with no skill review. Once, the skills went stale over four releases. So before each release:

1. Run `git diff --stat <last-tag> HEAD`, and read the CHANGELOG section of the new release.
2. Read each skill in `skills/` and `.agents/skills/`, and the reference files of each. Fix each fact that is no longer true. Add each new feature, command, and lesson that the skill owns. The user skill `skills/herdspace/` must match the keys and commands of the release: check each one against the code.
3. Merge the skill changes before the release pull request.

The code can change after the last tag while a skill stays the same. Then `tools/release.sh --preflight` prints a reminder that names that skill. The reminder does not stop the release. A skill with no change can still be current, so read it, and decide.

## What a release holds

| File | Use |
|------|-----|
| `bootstrap.sh` | The setup, with the tag written in it. From `curl`, it downloads the archive of its own tag. |
| `herdspace-<tag>.tar.gz` | Each file that git tracks, and each new file that git does not ignore, except `tests/`, `docs/media/`, and `dist/`. A build with no `--publish` can also hold files that are not committed yet. Only `--publish` needs a clean folder. |
| `install.sh` and `hopen-<tag>.tar.gz` | The install of only `hopen`, its Python package `lib/hopen/`, and its templates. `install.sh` also removes the modules of an older `hopen` that the release no longer has. |
| `SHA256SUMS` | The checksums that `bootstrap.sh` and `install.sh` compare. |

The `hopen` in both archives has the tag in `HOPEN_VERSION`. In an early pre-release, the full archive held `HOPEN_VERSION="dev"`, and `bootstrap.sh --check` reported the `hopen` from `install.sh` as changed. If you change `tools/release.sh`, run `tests/test-install.sh`. It builds a release and installs from it.

## After a publish

1. Make sure that `https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh` and `install.sh` return 200.
2. Install `hopen` with `install.sh`, and make sure that `hopen --version` shows the new tag.
4. Run `bootstrap.sh server --check` from `curl`. It changes nothing in the setup. It only downloads the release files.
5. The workflow "Release check" starts by itself for a published release. Right after a publish, the new files and the `releases/latest` link can fail to download for a short time. So its install jobs first run `tools/wait-release-files.sh`. If an install job still fails within seconds, run the failed jobs again with `gh run rerun <run-id> --failed` before you look for a bug. Its job "Release files match the tag" builds the release again from the tag, compares each published file with the build, and signs the files with an attestation. If this job fails, a release file differs from its tag: tell the person at once, and do not use the release. The other jobs install the release on Linux and macOS runners and try each feature. They do not run for a pre-release. Wait for the result:

   ```bash
   gh run list --workflow release.yml --limit 1
   ```

6. Follow the `herdspace-test` skill to run `tests/run-release-check.sh --version <tag>`. It installs the published release in fresh sandboxes and runs the tour of each feature. Report each sandbox that it skipped. Before the tag, `--preflight` runs the same check on the built files with `--dist`, on Linux only, so the macOS part runs only after the publish.

## Update the notes of a published release

The notes of a release can change after the publish. The tag and the release files stay the same. To write the notes of a release again, for example after a fix in `CHANGELOG.md`:

```bash
tools/release-notes.sh 0.1.2 --repo MussaCharles/herdspace >/tmp/notes.md
```

```bash
gh release edit 0.1.2 --repo MussaCharles/herdspace --notes-file /tmp/notes.md
```

Read the file before the edit. Change one release first, and look at its page.

## Lessons

- When a release removes a feature, the upgrade tests (`tests/test-upgrade.sh`, `tests/run-macos.sh upgrade`) must run the checks of the removal only for a base release that had the feature. In 0.33.0, they expected a Neovim in every old release, so an update from 0.32.0 failed. Run `tests/run-upgrade.sh` and `tests/run-macos.sh upgrade` from the newest release before you start the matrix.
- In 0.32.0, the tour (`tests/tour-release.sh`) failed after the publish: a change had made the viewer the default for `hopen --find`, and the tour still expected the editor. `--preflight` now runs the tour on the built files before the tag, and `--publish` needs `dist/<tag>.tour-ok`. When you change a feature that a person sees, change `tests/tour-release.sh` in the same pull request.
- The hopen archive of 0.21.0 held `__pycache__` folders, because a test run of Python in the release clone made them. `release.sh` now copies only the files that git tracks. Run the Python checks in a second clone, and read the job "Release files match the tag" after each release.
- In 0.33.0, five features went in as separate pull requests that all touched the viewer. A feature that both the viewer and the reader can have goes into `lib/hopen/interact.py`, and a test fails when a screen defines one of its methods again.
- Merge `main` into a release branch last. After each merge, commit the merge first, then run `tools/known-hashes.sh`, and commit `bootstrap/known-hashes.tsv`. The script reads only committed files, and a stale list fails "Fast checks" and makes an upgrade with no manifest ask about a file (0.28.0).
- Never switch branches while a test matrix or a benchmark runs: it tests the wrong tree.
- In 0.30.1, a job hung, then failed only on some runs, because the stopped-setup test stopped the setup in the middle of a download and left a half folder that broke every later start. A test that stops a setup at a fixed time can stop any download: for each folder that the setup downloads, check that a half folder is downloaded again. Read the full setup log in the artifact of the job (`linux-server-logs-*`), not only the step output.
- In 0.35.1, the Release check of 0.34.0 (`pass=0 exit=1`) turned out to be an Ubuntu mirror in a sync, found only in the log of the first attempt of the run, and Ghostty crashed (SIGSEGV) during image captures. Read the log of the first attempt (`gh api repos/<repo>/actions/runs/<id>/attempts/1/jobs`) before you decide that a failure has no cause. When a pull request fails in a test that it does not touch, record the test name and the round or line in a comment on its issue, and run the failed jobs again once.
- CodeQL can stop a pull request with an alert. Only the owner dismisses an alert. Write the reason, and wait.

## Rules

- Do not change a published tag. If a release is wrong, publish a new one. `--publish` stops when the tag already has a release.
- Do not put install commands in the release notes. The notes link to the install steps.
- Keep `CHANGELOG.md` a list of changes for people, as Keep a Changelog says. The list of pull requests goes only in the release notes.
