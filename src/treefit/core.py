"""Read the raw tree, then check portable-name rules without checking it out."""

from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import unicodedata

_RESERVED = re.compile(r"(?:CON(?:IN\$|OUT\$)?|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³])", re.IGNORECASE | re.ASCII)
_FORBIDDEN = re.compile(r'[<>:"\\|?*\x00-\x1f]')
_TREE_ID = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_POLICY = "portable-v2"
TREE_OUTPUT_LIMIT = 64 * 1024 * 1024


class TreefitError(ValueError):
    """The requested Git tree could not be read. Inspect code and details."""

    def __init__(self, message: str, code: str = "invalid_tree", **details):
        super().__init__(message)
        self.code = code
        self.details = details


def _git_env():
    # A hook's ambient repository variables must not override --repo.
    drop = {"GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_GRAFT_FILE", "GIT_SHALLOW_FILE", "GIT_REPLACE_REF_BASE",
            "GIT_NAMESPACE", "GIT_PREFIX"}
    env = {k: v for k, v in os.environ.items() if k not in drop}
    return {
        **env, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
        "GIT_NO_REPLACE_OBJECTS": "1",
        # Missing objects are errors, not permission to fetch.
        "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "",
    }


def _git(repo: str | Path, *args: str, failure: str, message: str) -> bytes | bytearray:
    try:
        command = ["git", "-C", os.fspath(repo), *args]
        env = _git_env()
        if args[0] == "ls-tree":
            # An untrusted PR can name many entries. Do not let ls-tree grow
            # the output buffer without bound; reaping the child is mandatory.
            with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, env=env) as p:
                raw = bytearray()
                while chunk := p.stdout.read(64 * 1024):
                    if len(raw) + len(chunk) > TREE_OUTPUT_LIMIT:
                        p.kill()
                        raise TreefitError("raw Git tree listing exceeds 64 MiB; no partial report",
                                           "tree_listing_too_large")
                    raw.extend(chunk)
                if p.wait():
                    raise TreefitError(message, failure)
                return raw
        p = subprocess.run(command, check=False, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    except (OSError, ValueError) as exc:
        if isinstance(exc, TreefitError):
            raise
        raise TreefitError("could not run Git; check Git installation and repository path", "git_unavailable") from exc
    if p.returncode:
        raise TreefitError(message, failure)
    return p.stdout


def _paths(raw: bytes | bytearray):
    # -z yields raw path bytes. Tabs and newlines in a path are not delimiters.
    start = 0
    while start < len(raw):
        end = raw.find(b"\0", start)
        if end < 0:
            raise TreefitError("Git returned an incomplete tree listing")
        metadata, sep, path = bytes(raw[start:end]).partition(b"\t")
        start = end + 1
        parts = metadata.split()
        if not sep or not path or len(parts) != 3 or not _TREE_ID.fullmatch(parts[2]):
            raise TreefitError("Git returned an invalid tree entry")
        yield parts[0], path


def _key(name: str) -> str:
    # Deliberately conservative portability approximation, not an emulator.
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name.rstrip(" .")).casefold())


def _display(raw: bytes) -> str:
    # Presentation alone is not an identifier. For invalid UTF-8 findings, the
    # report also includes exact original bytes encoded as hex.
    return raw.decode("utf-8", errors="backslashreplace")


def _invalid_utf8(text):
    return any("\udc80" <= c <= "\udcff" for c in text)


def _findings(entries):
    groups = {}
    findings = []
    counts = {"files": 0, "directories": 0, "symlinks": 0, "gitlinks": 0}
    kinds = {b"040000": "directories", b"120000": "symlinks", b"160000": "gitlinks"}

    def record(code, paths, kind, **extra):
        paths = tuple(sorted(paths))
        if any(_invalid_utf8(p.decode("utf-8", errors="surrogateescape")) for p in paths):
            extra["paths_hex"] = [p.hex() for p in paths]
        findings.append((paths, code, {
            "code": code, "paths": [_display(path) for path in paths], "kind": kind,
            **extra,
        }))

    for mode, path in entries:
        kind = kinds.get(mode, "files")
        counts[kind] += 1
        parent, _, component = path.rpartition(b"/")
        name = component.decode("utf-8", errors="surrogateescape")
        invalid = _invalid_utf8(name)
        if invalid:
            record("invalid_utf8", (path,), kind)
        if _FORBIDDEN.search(name):
            record("windows_character", (path,), kind)
        if name.endswith((" ", ".")):
            record("windows_trailing_character", (path,), kind)
        stem = name.rstrip(" .").split(".")[0].rstrip(" ")
        if _RESERVED.fullmatch(stem):
            record("windows_device_name", (path,), kind)
        # This budget is a usual component maximum, not a total-path promise.
        if len(component) > 255:
            record("component_over_255_bytes", (path,), kind, bytes=len(component))
        # Don't infer normalized competitors for names that have no Unicode spelling.
        if not invalid:
            groups.setdefault((parent, _key(name)), []).append(path)
    for paths in groups.values():
        if len(paths) > 1:
            record("portable_name_collision", paths, "collision")
    return counts, [row for _, _, row in sorted(findings, key=lambda x: x[:2])]


def _resolve(repo, expr, *, failure, message):
    oid = _git(repo, "rev-parse", "--verify", "--end-of-options", expr,
               failure=failure, message=message).strip()
    if not _TREE_ID.fullmatch(oid):
        raise TreefitError("Git did not return exactly one object ID", failure)
    return oid.decode("ascii")


def inspect(repo: str | Path = ".", revision: str = "HEAD", *,
            expect_commit: str | None = None) -> dict:
    """Read a local Git tree. With expect_commit, verify the ref and pin the commit."""
    if not isinstance(revision, str) or not revision or "\0" in revision:
        raise TreefitError("revision must be a nonempty Git revision name", "invalid_revision")
    if expect_commit is not None and (
        not isinstance(expect_commit, str) or
        not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", expect_commit)
    ):
        raise TreefitError("expected commit must be a full lowercase 40- or 64-digit Git SHA",
                           "invalid_expected_commit")
    _git(repo, "rev-parse", "--git-dir", failure="repository_unavailable",
         message="path is not a readable Git repository; check --repo")
    resolved_commit = None
    if expect_commit is not None:
        resolved_commit = _resolve(repo, revision + "^{commit}", failure="commit_unavailable",
                                   message="revision does not resolve to a locally available commit")
        if resolved_commit != expect_commit:
            raise TreefitError("resolved commit does not match the expected commit; fetch the correct "
                               "PR head or rerun for its latest event", "commit_mismatch",
                               expected_commit=expect_commit, actual_commit=resolved_commit)
    # Use the verified immutable commit, never re-read a mutable ref after validating it.
    oid = _resolve(repo, (resolved_commit or revision) + "^{tree}",
                   failure="tree_unavailable", message="could not resolve a local tree; check --rev and fetch depth")
    raw = _git(repo, "ls-tree", "-r", "-t", "-z", "--full-tree", oid, failure="tree_unavailable",
               message="could not read the local Git tree; make sure the selected tree objects are available")
    counts, findings = _findings(_paths(raw))
    result = {
        "format_version": 1, "policy": _POLICY, "tree": oid,
        "entries": counts, "findings": findings,
    }
    if resolved_commit is not None:
        result["commit"] = resolved_commit
    return result
