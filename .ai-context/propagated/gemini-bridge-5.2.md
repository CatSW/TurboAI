tid: 5.2
## TO 5.4
- `.turbo-ai/artifacts/aistudio-rename.py`: versione finale `1.2` (`default_downloads()` delega a `downloads_path.get_downloads_path()`)
- `.turbo-ai/artifacts/list-files.py`: versione finale `3.1` (`get_downloads_dir()` delega a `downloads_path.get_downloads_path()`, rimosso `ctypes`/`SHGetKnownFolderPath`, ritorno `str`, `RuntimeError` se assente)
- Esito `ToolsTests/UnitTests/AiStudioRename/test_aistudio_rename.py`: PASS (Ran 30 tests in 0.176s, OK)
