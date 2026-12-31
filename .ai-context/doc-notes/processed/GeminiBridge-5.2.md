tid: 5.2
## Cosa cambia
- `aistudio-rename.py` (1.2): `default_downloads()` delega a `downloads_path.get_downloads_path()` (rimosso `USERPROFILE`, aggiornato `help` di `--downloads`).
- `list-files.py` (3.1): `get_downloads_dir()` rimuove il blocco `ctypes`/`SHGetKnownFolderPath` e delega a `downloads_path.get_downloads_path()`, preservando ritorno `str` e `RuntimeError` se assente.
## Per chi
- Sviluppatore e utente (risoluzione uniforme di `Downloads` con supporto redirezioni Windows).
## File e comandi toccati
- `.turbo-ai/artifacts/aistudio-rename.py`
- `.turbo-ai/artifacts/list-files.py`
## Decisioni e motivo
- Loader locale via `importlib.util.spec_from_file_location` ancorato a `Path(__file__).resolve().parent` con riuso di `sys.modules["downloads_path"]` per funzionare senza `.turbo-ai/artifacts` in `sys.path`.
## Documenti da aggiornare
- Nessun doc di prodotto immediato; consolidamento/changelog previsto nel task di documentazione della milestone M5 (5.4).
