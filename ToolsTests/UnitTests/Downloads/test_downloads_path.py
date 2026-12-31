# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Risoluzione Downloads condivisa: Registro mockato, fallback, uso negli script."""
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


class MigratedToolsDownloadsPathTests(unittest.TestCase):
    def setUp(self):
        self._orig_env = os.environ.copy()
        self._has_downloads_mod = "downloads_path" in sys.modules
        self._orig_downloads_mod = sys.modules.get("downloads_path")
        self._has_winreg = "winreg" in sys.modules
        self._orig_winreg = sys.modules.get("winreg")
        self._loaded_modules = []
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.tmp = Path(self._tmpdir.name)
        self.redirected = self.tmp / "OneDrive" / "Downloads"
        self.redirected.mkdir(parents=True)
        self.fake_home = self.tmp / "FakeHome"
        self.fake_home.mkdir()

    def tearDown(self):
        for mod_name in self._loaded_modules:
            sys.modules.pop(mod_name, None)
        if self._has_downloads_mod:
            sys.modules["downloads_path"] = self._orig_downloads_mod
        else:
            sys.modules.pop("downloads_path", None)
        if self._has_winreg:
            sys.modules["winreg"] = self._orig_winreg
        else:
            sys.modules.pop("winreg", None)
        for key in list(os.environ):
            if key not in self._orig_env:
                os.environ.pop(key, None)
        for key, value in self._orig_env.items():
            if os.environ.get(key) != value:
                os.environ[key] = value

    def _load_and_run(self, name, file_name, reg_value, action=None, env_overrides=None, env_remove=()):
        sys.modules.pop("downloads_path", None)
        sys.modules.pop(name, None)
        self._loaded_modules.append(name)
        try:
            with mock.patch.dict(os.environ, {}, clear=False), \
                 mock.patch.dict(sys.modules, {"winreg": fake_winreg(reg_value)}), \
                 mock.patch.object(sys, "platform", "win32"), \
                 mock.patch.object(Path, "home", return_value=self.fake_home):
                for key in env_remove:
                    os.environ.pop(key, None)
                if env_overrides:
                    os.environ.update(env_overrides)
                mod = load(name, file_name)
                return mod if action is None else action(mod)
        finally:
            sys.modules.pop(name, None)
            sys.modules.pop("downloads_path", None)

    def test_plan_apply_uses_redirected_registry(self):
        mod = self._load_and_run(
            "pa_dl_redirected",
            "plan-apply.py",
            reg_value=str(self.redirected),
            env_remove=("TURBOAI_TOLLM_PATH",),
        )
        self.assertEqual(mod.TO_LLM_PATH, self.redirected / "ToLlm.txt")

    def test_plan_apply_falls_back_on_registry_oserror(self):
        mod = self._load_and_run(
            "pa_dl_fallback",
            "plan-apply.py",
            reg_value=None,
            env_remove=("TURBOAI_TOLLM_PATH",),
        )
        self.assertEqual(mod.TO_LLM_PATH, self.fake_home / "Downloads" / "ToLlm.txt")

    def test_plan_apply_env_override_takes_precedence(self):
        override = self.tmp / "override" / "ToLlm.txt"
        mod = self._load_and_run(
            "pa_dl_override",
            "plan-apply.py",
            reg_value=str(self.redirected),
            env_overrides={"TURBOAI_TOLLM_PATH": str(override)},
        )
        self.assertEqual(mod.TO_LLM_PATH, override)

    def test_startup_llm_session_uses_redirected_registry(self):
        mod = self._load_and_run(
            "sl_dl_redirected",
            "startup-llm-session.py",
            reg_value=str(self.redirected),
        )
        self.assertEqual(mod.TO_LLM_PATH, self.redirected / "ToLlm.txt")

    def test_startup_llm_session_falls_back_on_registry_oserror(self):
        mod = self._load_and_run(
            "sl_dl_fallback",
            "startup-llm-session.py",
            reg_value=None,
        )
        self.assertEqual(mod.TO_LLM_PATH, self.fake_home / "Downloads" / "ToLlm.txt")

    def test_aistudio_rename_uses_redirected_registry_ignoring_userprofile(self):
        decoy_profile = self.tmp / "DecoyProfile"
        (decoy_profile / "Downloads").mkdir(parents=True)
        result = self._load_and_run(
            "ar_dl_redirected",
            "aistudio-rename.py",
            reg_value=str(self.redirected),
            action=lambda m: m.default_downloads(),
            env_overrides={"USERPROFILE": str(decoy_profile)},
        )
        self.assertEqual(result, self.redirected)
        self.assertNotEqual(result, decoy_profile / "Downloads")

    def test_aistudio_rename_falls_back_on_registry_oserror_ignoring_userprofile(self):
        decoy_profile = self.tmp / "DecoyProfile"
        (decoy_profile / "Downloads").mkdir(parents=True)
        res_with_decoy = self._load_and_run(
            "ar_dl_fallback_decoy",
            "aistudio-rename.py",
            reg_value=None,
            action=lambda m: m.default_downloads(),
            env_overrides={"USERPROFILE": str(decoy_profile)},
        )
        self.assertEqual(res_with_decoy, self.fake_home / "Downloads")
        self.assertNotEqual(res_with_decoy, decoy_profile / "Downloads")

        res_without_var = self._load_and_run(
            "ar_dl_fallback_no_var",
            "aistudio-rename.py",
            reg_value=None,
            action=lambda m: m.default_downloads(),
            env_remove=("USERPROFILE",),
        )
        self.assertEqual(res_without_var, self.fake_home / "Downloads")

    def test_list_files_uses_redirected_registry_returns_str(self):
        result = self._load_and_run(
            "lf_dl_redirected",
            "list-files.py",
            reg_value=str(self.redirected),
            action=lambda m: m.get_downloads_dir(),
        )
        self.assertIsInstance(result, str)
        self.assertEqual(result, str(self.redirected))

    def test_list_files_falls_back_when_home_downloads_exists(self):
        home_downloads = self.fake_home / "Downloads"
        home_downloads.mkdir()
        result = self._load_and_run(
            "lf_dl_fallback",
            "list-files.py",
            reg_value=None,
            action=lambda m: m.get_downloads_dir(),
        )
        self.assertIsInstance(result, str)
        self.assertEqual(result, str(home_downloads))

    def test_list_files_raises_runtime_error_when_resolved_dir_missing(self):
        missing = str(self.tmp / "inesistente-lf-53")
        for label, reg_value in (("oserror", None), ("missing_registry_dir", missing)):
            with self.subTest(case=label):
                with self.assertRaises(RuntimeError):
                    self._load_and_run(
                        f"lf_dl_missing_{label}",
                        "list-files.py",
                        reg_value=reg_value,
                        action=lambda m: m.get_downloads_dir(),
                    )


if __name__ == "__main__":
    unittest.main()
