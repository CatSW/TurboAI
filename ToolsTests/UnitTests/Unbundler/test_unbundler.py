# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Hardening di unbundler.py: drive letter, traversal, symlink/junction escape."""
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ARTIFACTS = Path(__file__).resolve().parents[3] / ".turbo-ai" / "artifacts"
sys.path.insert(0, str(ARTIFACTS))


def load(name, file_name):
    spec = importlib.util.spec_from_file_location(name, ARTIFACTS / file_name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


U = load("unbundler_under_test", "unbundler.py")


def make_link(target, link):
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        import _winapi  # junction: non richiede privilegi su Windows

        _winapi.CreateJunction(str(target), str(link))


def remove_link(link):
    os.unlink(link) if os.path.islink(link) else os.rmdir(link)


def bundle(*paths):
    return "".join(f'<<<FILE path="{p}">>>\nx\n<<<END FILE>>>\n' for p in paths)


class UnbundlerSafetyTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)
        self.out = self.tmp / "out"

    def extract(self, *paths):
        src = self.tmp / "context-out-t.md"
        src.write_text(bundle(*paths), encoding="utf-8")
        return U.extract(src, self.out)

    def test_unsafe_paths_rejected_before_any_write(self):
        for bad in ("C:/x.txt", "C:\\x.txt", "C:x.txt", "../x", "a/../../x", "/etc/x", "\\\\srv\\x", "."):
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                self.extract("ok.txt", bad)
            self.assertFalse(self.out.exists(), bad)

    def test_link_escape_rejected(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        self.out.mkdir()
        make_link(outside, self.out / "link")
        self.addCleanup(remove_link, self.out / "link")
        with self.assertRaises(SystemExit):
            self.extract("ok.txt", "link/evil.txt")
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse((self.out / "ok.txt").exists())

    def test_safe_nested_path_extracted(self):
        self.assertEqual(self.extract("a/b.txt"), 1)
        self.assertEqual((self.out / "a" / "b.txt").read_text(encoding="utf-8"), "x")


if __name__ == "__main__":
    unittest.main()
