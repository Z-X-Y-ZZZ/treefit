"""Measure warm scans of a local Git tree on Linux; no fetch or checkout."""

import argparse
import json
from pathlib import Path
import statistics
import subprocess
import sys


RUN = """
import json, resource, subprocess, sys, time
start=time.perf_counter_ns()
p=subprocess.run(sys.argv[1:], capture_output=True, check=False)
ms=(time.perf_counter_ns()-start)/1_000_000
if p.returncode not in (0,1): sys.exit(p.stderr.decode(errors='replace'))
r=json.loads(p.stdout)
print(json.dumps({"ms": round(ms,2), "peak_child_mib": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024,2),
                  "exit": p.returncode, "entries": sum(r["entries"].values()), "findings":len(r["findings"]),
                  "tree":r["tree"], "commit":r.get("commit")}))
"""


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--treefit", required=True, type=Path, help="installed Treefit executable")
    p.add_argument("--repo", required=True, type=Path, help="already available local repo")
    p.add_argument("--rev", required=True, help="commit, tag, or tree")
    p.add_argument("--expect-commit", help="when set, time the pinned CI path")
    p.add_argument("--runs", type=int, default=7)
    args = p.parse_args(argv)
    if sys.platform != "linux":
        p.error("this benchmark reports process RSS units for Linux only")
    if args.runs < 3 or args.runs > 50:
        p.error("choose 3–50 runs")
    cmd = [str(args.treefit.resolve()), "--repo", str(args.repo), "--rev", args.rev, "--format", "json"]
    if args.expect_commit:
        cmd += ["--expect-commit", args.expect_commit]

    def run():
        r = subprocess.run([sys.executable, "-c", RUN, *cmd], capture_output=True, check=False)
        if r.returncode:
            p.error(r.stderr.decode(errors="replace").strip())
        return json.loads(r.stdout)

    # Discard a warm-up. These numbers deliberately do not include access to a remote.
    run()
    runs = [run() for _ in range(args.runs)]
    first = runs[0]
    stable = {k: first[k] for k in ("tree", "commit", "exit", "entries", "findings")}
    assert all(all(r[k] == stable[k] for k in stable) for r in runs)
    print(json.dumps({
        **stable, "warm_runs_ms": [r["ms"] for r in runs],
        "median_ms": round(statistics.median(r["ms"] for r in runs), 2),
        "range_ms": [min(r["ms"] for r in runs), max(r["ms"] for r in runs)],
        "max_child_rss_mib": max(r["peak_child_mib"] for r in runs),
    }, indent=2))


if __name__ == "__main__":
    main()
