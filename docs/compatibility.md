# Compatibility evidence and limits

## Verified on Linux

- Shallow bare repositories, exact SHA pinning, annotated release tag
  resolution and SHA-1/SHA-256 Git trees.
- A fetched PR ref changed to another commit with the **same tree** still
  fails with the expected/actual commit IDs. The tree resolution then uses
  the verified immutable commit, not a mutable ref.
- Findings retain the path of the actual offending Git entry, including
  controls escaped as JSON and original hex for invalid UTF-8.
- The Git listing is capped at 64 MiB of raw output. In the over-limit test
  the Git child is stopped and the comparison cannot emit a partial report.

See the [prior RC1 measured trial](verification.md) for the public PR, CI replay,
and performance, and the [RC2 console-name evidence](console-names-rc2.md).
The Git policy is deterministic within a Python Unicode
data version and does not claim equivalence to any one volume's behavior.

## Not verified in this RC

- No native checkout run on Windows NTFS or a case-insensitive macOS APFS
  volume. The CI matrix is configured to run portable Git-object tests
  there. That matrix is not a native checkout test. Findings are conservative warnings
  even if a particular volume happens to accept the name.
- No checkout guarantee for total absolute path length, legacy APIs,
  permissions, filesystem-order peculiarities, local symlink support, or
  paths not present in the selected Git tree.
- The public PR example was not run as a real GitHub Actions job. It uses
  Linux shell tooling and anonymous fetch; auth for private repos and
  enterprise GitHub endpoints is not covered by that example.
- No pathological Git object fuzzing or cold-cache benchmark. The bound
  limits raw listing data, not a hard cap on total process RSS.

Cross-platform name restrictions can differ from this profile; Microsoft
[documents the Windows naming rules](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file).
