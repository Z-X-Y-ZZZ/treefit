# Console handle aliases: what changed in RC2

In a Linux bare Git fixture, RC1 reported no issues for `CONIN$` and
`CONOUT$`. Microsoft's [console handle documentation](https://learn.microsoft.com/en-us/windows/console/console-handles)
describes both names as special inputs to CreateFile. CPython's Windows
path rules mark them reserved, and Git v2.56.1's upstream
[Win32 path predicate](https://github.com/git/git/blob/v2.56.1/compat/mingw.c#L3300-L3417)
rejected the names in an isolated Linux rules harness with `protectNTFS`
enabled. Neither check is native Windows behavior.

The RC2 rule matches the exact ASCII-case-insensitive basename, also when
it has a dot extension. Under the existing Windows stem rules, trailing
spaces on that stem do not make it portable. Examples:

| Flagged | Not flagged by this rule |
| --- | --- |
| `CONIN$` | `CONIN` |
| `cOnIn$.txt` | `CONIN$-notes.txt` |
| `CONOUT$.tar.gz` | `CONOUT.txt` |
| `docs/ConOut$` | `docs/pre-CONOUT$` |
| `conout$ .log` | `CONIN$$` |

The output code remains `windows_device_name`. A colon already triggers
`windows_character` independently; this doesn't emulate NTFS stream or
device behavior. The report labels the rule set `portable-v2`. The JSON
shape, exit statuses and behavior of case collisions and previously
supported device names are unchanged. Standard generated fixtures contain
the paths only as Git objects, never as Win32 device opens.

For a Linux demonstration without any checkout, run
`python examples/demo-console.py`. To rerun the installed comparison,
use `python examples/verify-console-delta.py /path/to/rc1/treefit /path/to/rc2/treefit`.
The source includes the script for a local replay of the minimum-permission
CI example. This does not establish support for every Windows
volume, every Git configuration, or a native checkout. The Mac normalization
and case-folding limitations continue to apply.

## Verified in this package

- Linux / Git 2.56.1 / Python 3.12.16: 24 tests passed with the installed RC2.
- The two installed versions were run on six classes of synthetic bare
  trees. The new device alarms matched the intended aliases and extensions.
  Ordinary lookalikes, classic Windows devices, existing case-collision
  handling, and the colon rule stayed unchanged.
- Repeating the entire prior naming probe changed the findings in exactly
  one class: the console aliases. The separate compiled upstream predicate
  rejected three mixed-case/suffix alias cases and accepted five lookalikes.
  This is reference code running on Linux, not a native checkout.
- The previously fetched public PR #1290, pinned by the full head SHA,
  scanned 112 entries and exited 0. The exact same public-workflow shell
  (with a local transport fixture) again returned 0 for clean, 1 for
  collision, and 2 for stale SHA and wrong wheel digest.

Windows NTFS, case-insensitive or case-sensitive APFS checkout, private
repository authentication, and GitHub-hosted Actions remain unverified.
