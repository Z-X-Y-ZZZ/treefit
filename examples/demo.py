"""Create two real Git trees and scan them without a checkout."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def git(repo, *args, data=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=data,
                          capture_output=True, check=True).stdout.strip()


def entry(kind, oid, name):
    mode, obj = ("040000", "tree") if kind == "directory" else ("100644", "blob")
    return f"{mode} {obj} ".encode() + oid + b"\t" + name.encode() + b"\0"


def main():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        git(repo, "init", "--bare", "--quiet")
        blob = git(repo, "hash-object", "-w", "--stdin", data=b"Example setup notes\n")
        docs = git(repo, "mktree", "-z", data=entry("file", blob, "setup.md"))
        broken = git(repo, "mktree", "-z", data=b"".join([
            entry("directory", docs, "Docs"),
            entry("directory", docs, "docs"),
            entry("file", blob, "aux.txt"),
            entry("file", blob, "café.txt"),
            entry("file", blob, "cafe\u0301.txt"),
        ]))
        fixed = git(repo, "mktree", "-z", data=b"".join([
            entry("directory", docs, "docs"),
            entry("file", blob, "notes.txt"),
            entry("file", blob, "café.txt"),
        ]))
        for label, oid, status in (("Before renaming", broken, 1), ("After renaming", fixed, 0)):
            print(label + ":", flush=True)
            run = subprocess.run([sys.executable, "-m", "treefit", "--repo", str(repo),
                                  "--rev", oid.decode()], check=False,
                                 env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
            if run.returncode != status:
                sys.exit(f"Expected status {status}; got {run.returncode}")
        print("Demo OK: the repaired tree passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
