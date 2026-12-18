# Prior Treefit 0.2.0rc1 trial

This is the preserved RC1 trial. For the separately verified RC2 delta,
see [console names in RC2](console-names-rc2.md) and the RC2 outcome files.

Tested with Linux, Git 2.56.1, Python 3.12.16, and the offline-installed RC
wheel. Run the local replay and benchmark below to reproduce the checks
in your environment.

## Exact-revision public PR

Using anonymous GitHub HTTPS and a shallow bare repository, fetched
[pre-commit/pre-commit-hooks PR #1290](https://github.com/pre-commit/pre-commit-hooks/pull/1290).
The observed head was `24c39ec653185c53642006266e6c29917c1b0cca`. Running
with that exact expectation scanned 112 entries and returned 0. Providing
the known **base SHA** `cc3b3aa750dede728c7b218135ccb7d4fe36a59f` as the
expected head deliberately returned 2. Stdout was empty; stderr identified
`commit_mismatch` and both commit IDs. There was no working tree checkout.

The unit test also moves a ref between commit resolution and tree
resolution and shows that the audit reads the verified immutable object.

## Workflow replay

The included shell block in `examples/ci/public-pr.yml` was replayed
against a disposable local Git remote. Only the transport was changed from
GitHub HTTPS to a local fixture; the refspecs, checksum, wheel install and
audit were the same. Results:

- Verified clean head: **0**.
- Verified case-conflicting head that also replaced the wheel in the
  PR tree: **1** (the trusted base wheel was installed and ran normally).
- Mismatched expected event SHA: **2** without a partial scan.
- Unapproved wheel checksum: **2** before installation.

To repeat the replay on Linux: `python examples/verify-ci-recipe.py /path/to/rc.whl`.
The public-PR fetch above validates the actual HTTPS ref sequence separately.
The workflow has **not** been run on GitHub-hosted Actions, and has **not**
been tested as a private-repository authentication solution.

## Warm performance on larger trees

Seven runs per tree, after one unreported warm-up, with exact SHA pinning.
Times include launching the CLI, Git reads and JSON serialization to a
pipe. RSS is the maximum Linux child-process peak observed across runs;
it is not the sum of resident memory across subprocesses. Measurements
exclude fetching, checkout, and cold caches.

| Tree | Entries scanned | Findings | Median | Min–max | Peak child RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Actual CPython v3.14.0, commit `ebf955d…` | 5,668 | 0 | 188.4 ms | 157.09–282.29 ms | 12.25 MiB |
| Synthetic 200-directory bare Git tree | 50,400 | 0 | 542.4 ms | 473.01–755.97 ms | 32.06 MiB |

These are measurements from one Linux environment, not service guarantees.
The second case is deliberately clean and uses repeated content; it measures
larger path and grouping volume, not real-world blob I/O. This command reads
only names, tree references and modes, not blobs.

To repeat the larger fixture:

```sh
sha="$(python examples/make-large-fixture.py /tmp/treefit-scale-demo.git)"
python examples/benchmark.py --treefit "$(command -v treefit)" \
  --repo /tmp/treefit-scale-demo.git --rev HEAD --expect-commit "$sha"
```

See [compatibility limits](compatibility.md) for Windows and macOS.
