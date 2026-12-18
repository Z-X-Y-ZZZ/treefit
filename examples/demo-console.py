"""Demonstrate the console-name rule without opening any device or checking out files."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)

        def git(*args, data=None):
            return subprocess.run(["git", "-C", str(repo), *args], input=data,
                                  capture_output=True, check=True).stdout.strip()

        def scan(names):
            records = b"".join(b"100644 blob " + blob + b"\t" + n.encode() + b"\0" for n in names)
            oid = git("mktree", "-z", data=records).decode()
            return subprocess.run([sys.executable, "-m", "treefit", "--repo", str(repo),
                                   "--rev", oid, "--format", "text"], check=False,
                                  env={**os.environ, "PYTHONPATH": str(ROOT / "src")}).returncode

        git("init", "--bare", "--quiet", "--object-format=sha1")
        blob = git("hash-object", "-w", "--stdin", data=b"synthetic names only\n")
        print("Console handle aliases (bare Git tree only):", flush=True)
        assert scan(["cOnIn$.txt", "CONOUT$.tar.gz"]) == 1
        print("Similar ordinary names (bare Git tree only):", flush=True)
        assert scan(["CONIN$-notes.txt", "CONOUT.txt"]) == 0
        print("No Win32 API or real console handle was used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
