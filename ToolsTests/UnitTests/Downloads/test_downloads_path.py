# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Risoluzione Downloads condivisa: Registro mockato, fallback, uso nei tre script."""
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


import downloads_path as D


def fake_winreg(value=None):
    def query(key, name):
        if value is None:
            raise OSError("assente")
        return value, 1

    return types.SimpleNamespace(
        HKEY_CURRENT_USER=0, OpenKey=lambda *a: object(),
        QueryValueEx=query, ExpandEnvironmentStrings=lambda s: s,
    )


class DownloadsPathTests(unittest.TestCase):
    def resolve(self, value):
        with mock.patch.dict(sys.modules, {"winreg": fake_winreg(value)}), \
             mock.patch.object(D.sys, "platform", "win32"):
            return D.get_downloads_path()

    def test_registry_value_used(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(self.resolve(td), Path(td))

    def test_fallback_when_key_missing_or_folder_absent(self):
        for value in (None, str(Path(tempfile.gettempdir()) / "inesistente-zv712")):
            self.assertEqual(self.resolve(value), Path.home() / "Downloads")

    def test_three_scripts_use_shared_resolution(self):
        sentinel = Path(tempfile.gettempdir())
        with mock.patch.object(D, "get_downloads_path", lambda: sentinel):
            w = load("w_dl", "from-llm-watcher.py")
            z = load("z_dl", "process-zip-and-scripts-from-llm.py")
            o = load("o_dl", "process-from-llm.py")
        self.assertEqual((w.DOWNLOADS, z.DOWNLOADS_PATH, o.DOWNLOADS_PATH), (sentinel,) * 3)


if __name__ == "__main__":
    unittest.main()
