"""Run the example's shell with a disposable local Git remote in place of GitHub."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def run(cmd, *, cwd=None, env=None, check=True, text=True):
    return subprocess.run(cmd, cwd=cwd, env=env, check=check, text=text, capture_output=True)


def git(repo, *args):
    return run(["git", "-C", str(repo), "-c", "user.name=Treefit CI Test",
                "-c", "user.email=test@example.invalid", *args]).stdout.strip()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wheel", type=Path)
    args = p.parse_args()
    wheel = args.wheel.resolve(strict=True)
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()

    recipe = (Path(__file__).resolve().parent / "ci/public-pr.yml").read_text(encoding="utf-8")
    _, sep, body = recipe.partition("        run: |\n")
    assert sep
    cmd = "\n".join(line[10:] for line in body.splitlines())
    with tempfile.TemporaryDirectory() as root:
        temp = Path(root)
        source = temp / "synthetic"
        source.mkdir()
        git(source, "init", "--quiet", "--initial-branch=main", "--object-format=sha1")
        target = source / "ci/vendor" / wheel.name
        target.parent.mkdir(parents=True)
        shutil.copyfile(wheel, target)
        (source / "Readme.md").write_text("Baseline\n")
        git(source, "add", "--all")
        git(source, "commit", "--quiet", "-m", "trusted fixture base")
        base = git(source, "rev-parse", "HEAD")

        # A replacement package was proposed by the PR but must never be installed.
        target.write_bytes(b"Unapproved PR replacement, intentionally not a wheel\n")
        (source / "README.md").write_text("Synthetic PR conflict\n")
        (source / "do-not-run.sh").write_text("#!/bin/sh\nexit 93\n")
        git(source, "add", "--all")
        git(source, "commit", "--quiet", "-m", "candidate fixture")
        head = git(source, "rev-parse", "HEAD")
        git(source, "update-ref", "refs/pull/17/head", head)
        git(source, "update-ref", "refs/pull/18/head", base)

        # This is the one deliberate deviation from the example: exercise its
        # refspecs with a local Git upload-pack rather than the network transport.
        pattern = 'remote="https://github.com/$GITHUB_REPOSITORY.git"'
        assert cmd.count(pattern) == 1
        cmd = cmd.replace(pattern, 'remote="$TREEFIT_LOCAL_FIXTURE"')
        cmd = cmd.replace('protocol.https.allow=always', 'protocol.file.allow=always')
        env = {**os.environ, "RUNNER_TEMP": str(temp), "GITHUB_REPOSITORY": "owner/repo",
               "GITHUB_SERVER_URL": "https://github.com", "TREEFIT_LOCAL_FIXTURE": source.as_uri(),
               "PR_NUMBER": "17", "PR_SHA": head, "BASE_SHA": base,
               "APPROVED_WHEEL_SHA256": digest, "GIT_TERMINAL_PROMPT": "0"}

        def workflow(**override):
            return run(["bash", "-c", cmd], check=False, env={**env, **override})

        ok = workflow(PR_NUMBER="18", PR_SHA=base)
        assert ok.returncode == 0 and "Verified commit" in ok.stdout, (ok.stdout, ok.stderr)
        found = workflow()
        assert found.returncode == 1 and "portable_name_collision:" in found.stdout, (found.stdout, found.stderr)
        assert "Invalid wheel" not in found.stderr
        stale = workflow(PR_SHA=base)
        assert stale.returncode == 2 and "commit_mismatch" in stale.stderr, (stale.stdout, stale.stderr)
        assert "portable_name_collision:" not in stale.stdout
        checksum = workflow(APPROVED_WHEEL_SHA256="0" * 64)
        assert checksum.returncode == 2 and "checksum mismatch" in checksum.stderr, (checksum.stdout, checksum.stderr)
        print(json.dumps({
            "transport": "local file fixture; production example uses only HTTPS",
            "clean_verified": ok.returncode,
            "collision_verified_despite_candidate_wheel_replacement": found.returncode,
            "stale_commit_refused": stale.returncode,
            "unapproved_wheel_refused": checksum.returncode,
        }, indent=2))


if __name__ == "__main__":
    main()
