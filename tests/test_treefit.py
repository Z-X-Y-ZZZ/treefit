import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from treefit import TreefitError, inspect


class TreeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "--quiet", "--bare", "--object-format=sha1")
        self.blob = self.git("hash-object", "-w", "--stdin", data=b"unrelated contents\n")

    def git(self, *args, data=None):
        return subprocess.run(["git", "-C", str(self.repo), *args], input=data,
                              capture_output=True, check=True).stdout.strip()

    def tree(self, *names):
        entries = []
        for name in names:
            if isinstance(name, tuple):
                n, oid, mode, obj = name
            else:
                n, oid, mode, obj = name, self.blob, b"100644", b"blob"
            if isinstance(n, str):
                n = n.encode("utf-8")
            entries.append(mode + b" " + obj + b" " + oid + b"\t" + n + b"\0")
        return self.git("mktree", "-z", data=b"".join(entries)).decode()

    def audit(self, *names):
        return inspect(self.repo, self.tree(*names))

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "treefit", "--repo", str(self.repo), *args],
                              capture_output=True, text=True)

    def test_clean_tree_and_empty_tree(self):
        self.assertEqual(self.audit("logo.png", "readme.md")["findings"], [])
        self.assertEqual(self.audit()["entries"], {"files": 0, "directories": 0, "symlinks": 0, "gitlinks": 0})

    def test_casing_collision(self):
        r = self.audit("Docs.md", "docs.md", "guide.md")
        self.assertEqual(r["findings"], [{"code": "portable_name_collision",
                                          "kind": "collision", "paths": ["Docs.md", "docs.md"]}])

    def test_unicode_nfc_and_expanding_casefold(self):
        r = self.audit("cafe\u0301.md", "café.md", "straße", "STRASSE")
        groups = [row["paths"] for row in r["findings"]]
        self.assertEqual(groups, [["STRASSE", "straße"], ["cafe\u0301.md", "café.md"]])

    def test_windows_ending_and_alias(self):
        r = self.audit("notes.txt", "notes.txt.", "notes.txt ")
        self.assertEqual({e["code"] for e in r["findings"]},
                         {"windows_trailing_character", "portable_name_collision"})
        self.assertEqual(len(r["findings"]), 3)

    def test_windows_devices_even_with_extension(self):
        r = self.audit("NUL.txt", "com³", "Lpt1.data", "nul .dat", "COM0.txt", "NULsafe.md")
        self.assertEqual([e["paths"][0] for e in r["findings"]], ["Lpt1.data", "NUL.txt", "com³", "nul .dat"])

    def test_console_handle_names_case_and_extensions(self):
        nested = self.tree("ConOut$").encode()
        r = self.audit("CONIN$", "cOnIn$.txt", "ConOut$.tar.gz", "conout$ .log",
                       ("docs", nested, b"040000", b"tree"))
        self.assertEqual(r["policy"], "portable-v2")
        self.assertEqual({e["paths"][0] for e in r["findings"]},
                         {"CONIN$", "cOnIn$.txt", "ConOut$.tar.gz", "conout$ .log", "docs/ConOut$"})
        self.assertTrue(all(e["code"] == "windows_device_name" for e in r["findings"]))

    def test_lookalike_console_handle_names_are_not_rejected(self):
        r = self.audit("conin", "CONOUT", "CONIN$-notes.txt", "prefix-CONOUT$.txt",
                       "CONIN$$", ".CONIN$", "CONOUT$note.md", "guide.CONIN$")
        self.assertEqual(r["findings"], [])

    def test_colon_uses_the_existing_windows_character_rule(self):
        r = self.audit("CONIN$:metadata")
        self.assertEqual(r["findings"], [
            {"code": "windows_character", "kind": "files", "paths": ["CONIN$:metadata"]},
        ])

    def test_tab_newline_and_reserved_punctuation(self):
        r = self.audit("here\t\n.txt", "why?.md", 'colon:name')
        self.assertEqual([e["paths"][0] for e in r["findings"]], ["colon:name", "here\t\n.txt", "why?.md"])
        self.assertTrue(all(e["code"] == "windows_character" for e in r["findings"]))

    def test_component_limit_is_bytes(self):
        r = self.audit("a" * 255, "é" * 128)
        self.assertEqual(len(r["findings"]), 1)
        self.assertEqual(r["findings"][0]["bytes"], 256)
        self.assertEqual(r["findings"][0]["code"], "component_over_255_bytes")

    def test_uncodable_name_has_exact_hex(self):
        r = self.audit(b"no\xffname")
        finding = r["findings"][0]
        self.assertEqual(finding["code"], "invalid_utf8")
        self.assertEqual(finding["paths_hex"], [(b"no\xffname").hex()])
        self.assertIn(r"\xff", finding["paths"][0])

    def test_same_basename_in_different_directories_is_ok(self):
        sub = self.tree("same.txt").encode()
        r = self.audit(("examples", sub, b"040000", b"tree"),
                       ("docs", sub, b"040000", b"tree"))
        self.assertEqual(r["entries"]["directories"], 2)
        self.assertEqual(r["entries"]["files"], 2)
        self.assertEqual(r["findings"], [])

    def test_directory_and_file_alias(self):
        sub = self.tree("one.md").encode()
        r = self.audit(("READme", sub, b"040000", b"tree"), "README")
        self.assertEqual(r["findings"], [{"code": "portable_name_collision", "kind": "collision",
                                          "paths": ["README", "READme"]}])

    def test_symlink_only_lints_name_not_target(self):
        target = self.git("hash-object", "-w", "--stdin", data=b"/nowhere/aux.txt")
        r = self.audit(("link", target, b"120000", b"blob"))
        self.assertEqual(r["entries"]["symlinks"], 1)
        self.assertEqual(r["findings"], [])

    def test_repo_arg_not_overridden_by_hook_env(self):
        oid = self.tree("works.txt")
        with patch.dict(os.environ, {"GIT_DIR": str(self.repo / "other.git")}):
            self.assertEqual(inspect(self.repo, oid)["findings"], [])

    def test_bad_revision_and_option_like_revision(self):
        for rev in ("no-such-ref", "--help", ""):
            with self.subTest(rev=rev), self.assertRaises(TreefitError):
                inspect(self.repo, rev)

    def test_sha256_git_tree(self):
        path = self.repo / "sha256"
        subprocess.run(["git", "init", "--quiet", "--bare", "--object-format=sha256", str(path)],
                       check=True, capture_output=True)
        oid = subprocess.run(["git", "-C", str(path), "mktree"], input=b"",
                             check=True, capture_output=True).stdout.strip().decode()
        self.assertEqual(len(oid), 64)
        self.assertEqual(inspect(path, oid)["tree"], oid)

    def test_ref_to_commit_and_deterministic_cli(self):
        oid = self.tree("name", "NAME")
        commit = self.git("-c", "user.name=Treefit Tests",
                          "-c", "user.email=test@example.invalid", "commit-tree", oid,
                          data=b"Synthetic snapshot\n").decode()
        self.git("update-ref", "HEAD", commit)
        left = self.cli("--format", "json")
        right = self.cli("--format", "json")
        self.assertEqual(left.stdout, right.stdout)
        self.assertEqual(left.returncode, 1)
        self.assertEqual(left.stderr, "")
        self.assertEqual(json.loads(left.stdout)["tree"], oid)

    def make_commit(self, tree, message="synthetic revision", parent=None):
        flags = ("-p", parent) if parent else ()
        return self.git("-c", "user.name=Treefit Tests", "-c", "user.email=test@example.invalid",
                        "commit-tree", tree, *flags, data=(message + "\n").encode()).decode()

    def test_pinned_pr_head_reads_only_the_verified_commit(self):
        clean = self.tree("README.md")
        baseline = self.make_commit(clean)
        bad = self.tree("README.md", "readme.md", "build.sh")
        head = self.make_commit(bad, "proposed change", parent=baseline)
        self.git("update-ref", "refs/pull/7/head", head)
        outcome = inspect(self.repo, "refs/pull/7/head", expect_commit=head)
        self.assertEqual(outcome["tree"], bad)
        self.assertEqual(outcome["commit"], head)
        self.assertEqual(outcome["findings"][0]["paths"], ["README.md", "readme.md"])
        # The object including the script was read, not checked out or executed.
        self.assertFalse((self.repo / "build.sh").exists())

    def test_stale_pr_ref_fails_even_when_both_commits_have_the_same_tree(self):
        tree = self.tree("README.md")
        event_sha = self.make_commit(tree)
        newer = self.make_commit(tree, "updated metadata", parent=event_sha)
        self.git("update-ref", "refs/pull/7/head", newer)
        with self.assertRaises(TreefitError) as caught:
            inspect(self.repo, "refs/pull/7/head", expect_commit=event_sha)
        self.assertEqual(caught.exception.code, "commit_mismatch")
        self.assertEqual(caught.exception.details,
                         {"expected_commit": event_sha, "actual_commit": newer})
        exact = inspect(self.repo, event_sha, expect_commit=event_sha)
        self.assertEqual(exact["commit"], event_sha)
        self.assertEqual(exact["tree"], tree)

    def test_immutable_lookup_not_second_read_of_user_ref(self):
        from treefit import core
        oid = self.tree("readme.md")
        commit = self.make_commit(oid)
        ref = "refs/pull/8/head"
        moved = self.make_commit(oid, "another commit", parent=commit)
        self.git("update-ref", ref, commit)
        original = core._git

        def update_between_calls(repo, *args, **kwargs):
            value = original(repo, *args, **kwargs)
            if args[-1] == ref + "^{commit}":
                self.git("update-ref", ref, moved)
            return value

        with patch.object(core, "_git", side_effect=update_between_calls) as spy:
            result = core.inspect(self.repo, ref, expect_commit=commit)
        self.assertEqual(result["commit"], commit)
        self.assertTrue(any(call.args[-1] == commit + "^{tree}" for call in spy.call_args_list))
        self.assertFalse(any(call.args[-1] == ref + "^{tree}" for call in spy.call_args_list))

    def test_commit_errors_are_structured_and_stdout_is_empty(self):
        tree = self.tree("x")
        commit = self.make_commit(tree)
        for opts, code in ((["--rev", tree, "--expect-commit", commit], "commit_unavailable"),
                           (["--rev", tree, "--expect-commit", "bad"], "invalid_expected_commit"),
                           (["--rev", "no-such-rev"], "tree_unavailable"),
                           (["--repo", str(self.repo / "missing")], "repository_unavailable")):
            with self.subTest(code=code):
                result = self.cli("--format", "json", *opts)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertEqual(json.loads(result.stderr)["error"]["code"], code)

    def test_limited_listing_fails_before_partial_results(self):
        from treefit import core
        tree = self.tree("x.txt", "y.txt")
        with patch.object(core, "TREE_OUTPUT_LIMIT", 35):
            with self.assertRaises(TreefitError) as caught:
                inspect(self.repo, tree)
        self.assertEqual(caught.exception.code, "tree_listing_too_large")

    def test_cli_clean_error_and_text_escaping(self):
        result = self.cli("--rev", self.tree("ok.txt"))
        self.assertEqual(result.returncode, 0)
        invalid = self.cli("--rev=no-such-ref")
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(invalid.stdout, "")
        flagged = self.cli("--rev", self.tree("bad\nline"))
        self.assertEqual(flagged.returncode, 1)
        self.assertIn(r"bad\nline", flagged.stdout)


if __name__ == "__main__":
    unittest.main()
