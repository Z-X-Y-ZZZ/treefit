# Treefit

**Check whether a Git snapshot's names travel across filesystems, before
someone tries to check it out.**

A Linux build may happily commit both `Docs/Setup.md` and `docs/Setup.md`.
On a case-insensitive working tree those directories cannot reliably stay
separate. Run Treefit against the *Git object*, not the local file list:

```text
portable_name_collision: "Docs", "docs"
windows_device_name: "aux.txt"
portable_name_collision: "cafe\u0301.txt", "caf\u00e9.txt"
```

Treefit checks committed snapshots, tags, or tree IDs. It works even if your
filesystem cannot represent all the names in the tree, because it doesn't
need to check it out. Use it before tagging an SDK release or adding a
cross-platform distribution check to CI. It doesn't rename files, read blob
contents, or fetch missing objects.

[简体中文](docs/zh-CN.md) · [Rules and JSON format](docs/contract.md) · [CI integration](docs/ci.md) · [Console names (RC2)](docs/console-names-rc2.md) · [Release notes](RELEASE.md)

## Try it without installing

Requires **Python 3.10+** and **Git 2.30+**. In the extracted source:

```sh
python examples/demo.py
```

The demo builds two genuine trees in a temporary bare Git repository, so
it works even on a case-insensitive machine. The first checks for three
findings; the corrected tree passes. It doesn't touch your checkout.

## Use it in your repository

In a virtual environment, install from this checkout with
`python -m pip install .`. Then:

```sh
treefit --repo . --rev HEAD
treefit --repo . --rev v0.1.0 --format json
```

Swap in a tag or commit that exists in your repository; `HEAD` is the default.
To gate publication, scan the **exact** commit you're distributing. Other
branches, untracked files, staged-but-uncommitted changes, symlink targets,
and submodule contents are not scanned. A directory collision such as
`Docs` versus `docs` is reported at the conflicting names; descendants
do not each get a copied diagnostic.

| Exit | Meaning |
| --- | --- |
| 0 | Tree read successfully; no findings under the selected version of the policy |
| 1 | One or more findings |
| 2 | Invalid revision, unavailable local tree, or invalid CLI arguments |

With `--format json`, stdout contains a single report on exit 0 or 1. CI
should fail on both 1 and 2; neither means “safe to release.” For a
read-only check of a separate checkout, pass its path with `--repo`.

### What it flags

- Names that collide after Unicode NFC normalization, case folding, or
  trimming trailing spaces and dots, using a conservative portability key.
- Common documented Windows device and console-handle names, invalid characters, and
  trailing spaces/dots even without a competing name.
- Names that aren't valid UTF-8 or exceed a 255-byte component budget.

The policy favors avoiding compatibility problems over precisely modelling
any one volume. It does not guarantee that a checkout will succeed under a
particular filesystem, OS configuration, permissions, or total absolute
path length. A Linux-only project may intentionally accept a finding.

For a fetched PR, pin the commit supplied by the event rather than accepting
whatever the PR ref points to later:

```sh
treefit --repo "$BARE_REPO" --rev refs/treefit/pr-head --expect-commit "$PR_HEAD_SHA"
```

The syntax works with an exact full SHA, including for a commit whose tree
is identical to an older one. See [the example without token permissions](docs/ci.md)
and [the measured compatibility boundary](docs/compatibility.md).

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python examples/demo.py
```

[MIT License](LICENSE) · [Contributing](CONTRIBUTING.md)
