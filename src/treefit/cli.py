import argparse
import json
import sys

from . import TreefitError, __version__, inspect


def _json(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def main(argv=None):
    p = argparse.ArgumentParser(prog="treefit", description="Check a Git tree for non-portable names.")
    p.add_argument("--repo", default=".", metavar="PATH", help="Git working tree or bare repository")
    p.add_argument("--rev", default="HEAD", metavar="REV", help="commit, tag, or tree (default HEAD)")
    p.add_argument("--expect-commit", metavar="SHA", help="require --rev to resolve to this exact commit")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)
    try:
        result = inspect(args.repo, args.rev, expect_commit=args.expect_commit)
    except TreefitError as exc:
        details = {"code": exc.code, "message": str(exc), **exc.details}
        if args.format == "json":
            print(_json({"format_version": 1, "error": details}), file=sys.stderr)
        else:
            suffix = " " + _json(exc.details) if exc.details else ""
            print(f"treefit: {exc.code}: {exc}{suffix}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(_json(result))
    else:
        count = sum(result["entries"].values())
        issues = result["findings"]
        if "commit" in result:
            print(f"Verified commit {result['commit']}")
        print(f"{result['tree'][:12]}: checked {count} entries, {len(issues)} finding(s)")
        for row in issues:
            names = ", ".join(json.dumps(path, ensure_ascii=True) for path in row["paths"])
            print(f"{row['code']}: {names}")
    return int(bool(result["findings"]))
