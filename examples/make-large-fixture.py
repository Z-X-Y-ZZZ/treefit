"""Build a disposable 50,400-entry bare Git repository without a checkout."""

import argparse
from pathlib import Path
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path, help="a new directory, never overwritten")
    path = p.parse_args().directory
    path.mkdir()
    cwd = str(path)

    def git(*args, data=None):
        return subprocess.run(["git", "-C", cwd, *args], input=data, check=True,
                              capture_output=True).stdout.strip()

    git("init", "--bare", "--quiet", "--object-format=sha1")
    blob = git("hash-object", "-w", "--stdin", data=b"synthetic contents\n")
    prefix = b"100644 blob " + blob + b"\t"
    common = b"".join(prefix + f"file-{i:03d}.txt".encode() + b"\0" for i in range(250))
    entries = []
    for d in range(200):
        tree = git("mktree", "-z", data=common + prefix + f"id-{d:03d}.txt".encode() + b"\0")
        entries.append(b"040000 tree " + tree + b"\t" + f"section-{d:03d}".encode() + b"\0")
    root = git("mktree", "-z", data=b"".join(entries))
    commit = git("-c", "user.name=Treefit Benchmark", "-c", "user.email=test@example.invalid",
                 "commit-tree", root.decode(), data=b"Synthetic large tree\n")
    git("update-ref", "HEAD", commit.decode())
    print(commit.decode())


if __name__ == "__main__":
    main()
