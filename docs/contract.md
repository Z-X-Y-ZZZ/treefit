# `portable-v2` policy and JSON format

Treefit resolves the requested revision to a local Git tree. It lists all
entries, including directories, using the raw NUL-delimited form documented
for [git ls-tree](https://git-scm.com/docs/git-ls-tree). It never checks out
that tree. Output identifies the tree object ID (SHA-1 or SHA-256).

Rules apply to each entry's final name component:

| Code | When |
| --- | --- |
| `invalid_utf8` | The component has bytes that cannot decode as UTF-8 |
| `windows_character` | An ASCII control 0–31, a bracket `< >`, colon, double quote, backslash, vertical bar, question mark, or asterisk |
| `windows_trailing_character` | The component ends with a literal space or dot |
| `windows_device_name` | Its first dot-separated stem is CON, CONIN$, CONOUT$, PRN, AUX, NUL, COM/LPT followed by 1–9 or superscript ¹/²/³, ignoring ASCII case and trailing spaces on the stem |
| `component_over_255_bytes` | The original component takes more than 255 bytes |
| `portable_name_collision` | Two or more siblings have the same portable key |

The portable key is NFC of the casefolded NFC name after trailing ASCII
spaces and dots are removed. Collisions are only compared among siblings
in the original tree. If two directories would alias, their names are
flagged without also comparing descendants across those two directories.
Components that aren't valid UTF-8 aren't used for collision comparison.
The Windows rules are based on [Microsoft's naming conventions](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file);
the new console names are documented by [Microsoft's console handle
reference](https://learn.microsoft.com/en-us/windows/console/console-handles).
Only exact device stems match: `CONIN$.txt` and `CONOUT$.tar.gz` fail,
while `CONIN$-notes.txt` and `CONOUT.txt` do not match the device rule.
A colon is still rejected independently as an invalid character. The
Unicode comparison is Treefit's policy rather than exact Windows or
macOS semantics. Byte budgets, case rules, and minimum Git versions
should not be interpreted as filesystem guarantees.

## Example report

```json
{
  "format_version": 1,
  "policy": "portable-v2",
  "tree": "d924eb78bbce0000000000000000000000000000",
  "entries": {"files": 2, "directories": 2, "symlinks": 0, "gitlinks": 0},
  "findings": [
    {
      "code": "portable_name_collision",
      "kind": "collision",
      "paths": ["Docs", "docs"]
    }
  ]
}
```

This example ID is illustrative. Real tree IDs use 40 or 64 hexadecimal
digits. When `--expect-commit` is provided, a success/findings report also
includes `commit` with the exact verified commit. Runtime errors in JSON
mode instead go to stderr as `{"format_version":1,"error":{"code":"...",
"message":"..."}}`; `commit_mismatch` also includes `expected_commit` and
`actual_commit`. Entry counts include every listed entry; gitlinks are submodule
references, not the contents of the repository at that reference. Finding
`kind` is one of the entry count keys or `collision`. A single entry can
produce more than one finding. Path strings are repository-relative and
sorted by their original bytes, and findings by path list then code. They
never include the checkout location. If any path in a finding cannot be
decoded as UTF-8, `paths_hex` also provides the exact byte representation
of every path in that finding, in the same order. The component-length
finding includes the integer `bytes` field.

Identical input and Python Unicode data produce identical JSON. The tool
performs no file extraction or remediation; it reports policy findings.
