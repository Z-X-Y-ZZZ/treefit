# Use Treefit as a PR file-name gate

Use the commit you actually intend to scan. On GitHub Actions the event's
`pull_request.head.sha` is the contributor's exact head. The default
`GITHUB_SHA` of a `pull_request` workflow identifies the synthetic merge
commit, not the contributor's head. Both are useful, but they answer
different questions. [GitHub documents the distinction.](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)

## Minimal integration with an existing job

Install an approved, pinned Treefit wheel from your CI team's trusted
artifact storage. It requires Git and Python, no network access at runtime.
After your job has fetched a PR ref, use the event payload's full SHA:

```sh
treefit --repo "$GIT_OBJECTS_REPO" --rev "$FETCHED_PR_REF" \
  --expect-commit "$PR_EVENT_HEAD_SHA" --format json > treefit-report.json
```

A bare repository is fine. Verify the SHA and don't pass arbitrary text
from PR titles, bodies, branch names or filenames into shell commands.
Use a separate read-only job before packaging. Don't install the checker
or run tests from the PR just to scan the tree.

## Gate the exact candidate you release

**The PR-head example below is not a merge or release gate.** The base
can contain `Assets/ui.png` and a PR can contain `assets/logo.png`. Both
trees pass independently, but their merged tree contains a directory
name collision.

Obtain the exact candidate commit from the trusted merge or packaging
step, and fetch its objects into the repository being scanned. Then run:

```sh
treefit --repo "$GIT_OBJECTS_REPO" --rev "$RELEASE_CANDIDATE_SHA" \
  --expect-commit "$RELEASE_CANDIDATE_SHA" --format json
```

The two SHA arguments pin one object; they do not prove it is the object
you intend to release. Don't use a PR head or whatever happens to be
`HEAD` in its place. Stop on exit 1 (findings) or 2 (not checked).

## Drop-in example for a public GitHub.com repository

1. Review the RC wheel and keep a copy on your **trusted base branch**
   as `ci/vendor/treefit-0.2.0rc2-py3-none-any.whl`.
2. Compare its SHA-256 to the reviewed release manifest. Set repository
   Actions variable `TREEFIT_WHEEL_SHA256` to that digest.
3. Copy [public-pr.yml](../examples/ci/public-pr.yml) to
   `.github/workflows/treefit.yml`.

The example requests **no token permissions** and uses no secrets. It fetches
the exact base commit and installs only the checksum-approved wheel from
that base. It then fetches the PR-head ref, verifies the event SHA and scans
its Git tree without a checkout. A race where the ref advanced fails
closed with `commit_mismatch`; rerun for the new PR head rather than
dropping the expected SHA. Install and auditing themselves are offline.

The example is for public GitHub.com repositories. Private repositories
need a separately approved read-only fetch step; don't add a broad PAT to
this workflow. If an untrusted PR can modify its own workflow, don't treat
that file alone as an enforceable policy. Require the gate from a trusted,
centrally controlled workflow or apply a protected release gate on a known
base. Do not use this sample as authority to run code from a contributor.

## Distinguish risk from failure

| Code | Meaning and next action |
| --- | --- |
| Exit 0 | Verified scan has no findings. |
| Exit 1 | Names failed policy. Review `findings[].paths` and code, then rename in the source branch. |
| Exit 2 / `invalid_expected_commit` | Pass the full event commit SHA (not a branch name or abbreviation). |
| Exit 2 / `commit_mismatch` | The actual head is not the expected event head; the diagnostic contains both. |
| Exit 2 / `commit_unavailable` | The target ref or commit was not fetched locally, or resolves to a non-commit. |
| Exit 2 / `repository_unavailable` | Check the local path, Git permissions and ownership. |
| Exit 2 / `tree_unavailable` | The selected revision doesn't provide a locally readable tree; check the revision, shallow state, or missing tree objects. |
| Exit 2 / `tree_listing_too_large` | Raw Git output exceeded 64 MiB. Audit a different scope or review this exceptional snapshot manually. There is no partial result. |

JSON mode writes a normal report only on success/findings; runtime input
errors emit JSON on stderr and leave stdout empty. CLI syntax errors might
still be argparse text on stderr. Keep the exit status: avoid `|| true` or
a pipe which masks the command's exit code. CI logs render paths as quoted
JSON strings, not raw terminal or workflow directives.
