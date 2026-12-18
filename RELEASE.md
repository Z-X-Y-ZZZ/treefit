# Treefit 0.2.0rc2 — exact PR gates and console-name checks

**GitHub tag:** `v0.2.0rc2` · **Pre-release**

Audit file names in the Git tree you intend to release without checking
it out. Pin a fetched PR head to its event SHA and review name findings in
text or JSON. RC2 also catches Windows' `CONIN$` and `CONOUT$` console
aliases, including case variants and extensions. Similar names such as
`CONIN$-notes.txt` remain allowed.

Run `python examples/demo.py` for the quick intro, or
`python examples/demo-console.py` for the exact console-name case. The
prebuilt wheel installs offline; see `docs/ci.md` for the no-token workflow.

The policy is now `portable-v2`; the schema and exit codes are unchanged.
Linux verification is documented in the package. Windows NTFS, macOS
APFS checkouts still need actual runs before a stable compatibility claim.
The repository test matrix checks Git object handling, not native checkout
compatibility. The public PR example was replayed locally, not on hosted Actions.
