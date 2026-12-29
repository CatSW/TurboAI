#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.8
r"""
from-llm-watcher.py
Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
Version 1.8

Monitora la cartella Downloads (vedi downloads_path.py) e, quando arrivano file FromLlm-*, FromC-*.py
o context-request-*, lancia l'unico orchestratore process-from-llm.cmd
nella cartella .turbo-ai.

Lo spostamento effettivo dei file e la sanitizzazione dei nomi "adornati"
sono responsabilità di process-from-llm.py.
Questo watcher si limita a rilevare il file stabile e lanciare il .cmd.

Dalla v1.6 riconosce anche i download di Google AI Studio (ai_studio_code*.py|txt|md):
se aistudio-rename.py (accanto a questo script) e' caricabile, li rinomina in base al
marker scritto dal modello e lancia subito il flusso esistente sul file rinominato.
Se il modulo manca o fallisce, il watcher prosegue come prima (solo avviso in log).

Dalla v1.7 (aistudio-rename.py 1.1) sono candidati anche i `Generated File *.x-python`.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import time
import logging
import subprocess
from pathlib import Path
from typing import Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
from downloads_path import get_downloads_path  # noqa: E402

# ---------------------------------------------------------------------------
# Configurazione
# ---------------------------------------------------------------------------

def configure_utf8_stdio() -> None:
    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict")


def utf8_child_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


configure_utf8_stdio()

DOWNLOADS = get_downloads_path()
SCRIPT_DIR = Path(__file__).resolve().parent          # .../.turbo-ai/artifacts
CATSW_DIR = SCRIPT_DIR.parent                         # .../.turbo-ai

# Unico entry-point unificato (sostituisce i due vecchi .cmd)
PROCESS_CMD = CATSW_DIR / "process-from-llm.cmd"

# File da cui leggere canale (tai-state.json, chiave channel) e versione TurboAI (frontmatter versione-turbo-ai:)
TAI_STATE = CATSW_DIR.parent / ".ai-context" / "tai-state.json"
README_MD = CATSW_DIR / "Readme.md"

# Config posizione/dimensione finestra (aggiornata su Ctrl+C se cambiata)
WIN_POS_CONFIG = CATSW_DIR / "from-llm-watcher.json"
GET_WIN_POS_SCRIPT = SCRIPT_DIR / "get-win-pos.ps1"

CLR_CYAN = "\033[96m"
CLR_RESET = "\033[0m"

# Tempo di stabilizzazione (secondi) per considerare un file "completo"
STABLE_SECONDS = 2.0
# Tempo minimo tra due lanci sullo stesso file (anti-ripetizione)
COOLDOWN_SECONDS = 15.0

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("from-llm-watcher")

# ---------------------------------------------------------------------------
# Modulo opzionale: auto-rename dei download AI Studio
# ---------------------------------------------------------------------------
AISTUDIO_MODULE_PATH = SCRIPT_DIR / "aistudio-rename.py"


def load_aistudio_rename():
    """Carica aistudio-rename.py accanto allo script; None (con avviso) se manca o fallisce."""
    module_name = "aistudio_rename"
    if not AISTUDIO_MODULE_PATH.is_file():
        log.warning("%s non trovato: auto-rename AI Studio disattivato", AISTUDIO_MODULE_PATH.name)
        return None
    try:
        spec = importlib.util.spec_from_file_location(module_name, AISTUDIO_MODULE_PATH)
        if spec is None or spec.loader is None:
            raise ImportError("spec non valida")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module
    except Exception as exc:  # noqa: BLE001 - il watcher deve proseguire comunque
        sys.modules.pop(module_name, None)
        log.warning("%s non caricabile (%s): auto-rename AI Studio disattivato", AISTUDIO_MODULE_PATH.name, exc)
        return None


_aistudio = load_aistudio_rename()

# ---------------------------------------------------------------------------
# Stato
# ---------------------------------------------------------------------------
# file_path -> timestamp ultimo lancio
_last_launch: dict[Path, float] = {}
# file attualmente in fase di stabilizzazione
_pending: dict[Path, float] = {}          # path -> size visto l'ultima volta
_pending_time: dict[Path, float] = {}     # path -> quando abbiamo visto quella size
# candidati AI Studio esaminati e lasciati intatti: path -> ((mtime_ns, size), retry_at)
_aistudio_ignored: dict[Path, tuple[tuple[int, int], float]] = {}

# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------
def is_fromllm(path: Path) -> bool:
    name = path.name
    lower = name.lower()
    if (
        "fromllm-" in lower
        and any(lower.endswith(ext) or f"{ext}." in lower for ext in (".zip", ".py", ".ps1"))
    ) or (
        name.startswith("FromLlm-")
        and path.suffix.lower() in {".zip", ".py", ".ps1"}
    ):
        return True
    if (
        "fromc-" in lower
        and (lower.endswith(".py") or ".py." in lower)
    ) or (
        name.startswith("FromC-")
        and path.suffix.lower() == ".py"
    ):
        return True
    return False


_FRONTMATTER_KV_RE = re.compile(r"^([\w-]+):\s*(.+?)\s*$")


def read_frontmatter_field(path: Path, key: str) -> Optional[str]:
    """Legge un campo dal blocco frontmatter YAML (--- ... ---) di un file markdown."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return None

    if not lines or lines[0].strip() != "---":
        return None

    for line in lines[1:]:
        if line.strip() == "---":
            break
        m = _FRONTMATTER_KV_RE.match(line)
        if m and m.group(1) == key:
            return m.group(2).strip()

    return None


def get_channel_letter() -> str:
    """Legge `channel` da .ai-context/tai-state.json; '?' se stato assente o illeggibile."""
    try:
        data = json.loads(TAI_STATE.read_text(encoding="utf-8-sig"))
        value = data.get("channel")
    except (OSError, ValueError, AttributeError):
        return "?"
    return value.strip() if isinstance(value, str) and value.strip() else "?"


def get_turboai_version() -> str:
    """Legge 'versione-turbo-ai:' dal frontmatter di Readme.md."""
    return read_frontmatter_field(README_MD, "versione-turbo-ai") or "?"


_WT_POS_RE = re.compile(r'set "WT_POS=(-?\d+),(-?\d+)"')
_WT_SIZE_RE = re.compile(r'set "WT_SIZE=(\d+),(\d+)"')


def get_current_win_geometry(ps1_path: Path) -> Optional[tuple[int, int, int, int]]:
    """Invoca get-win-pos.ps1 senza argomenti (modalità non interattiva) e
    ne fa il parsing per ottenere (x, y, width, height) della finestra corrente."""
    try:
        result = subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps1_path)],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return None

    if result.returncode != 0:
        return None

    x = y = w = h = None
    for line in result.stdout.splitlines():
        m = _WT_POS_RE.search(line)
        if m:
            x, y = int(m.group(1)), int(m.group(2))
            continue
        m = _WT_SIZE_RE.search(line)
        if m:
            w, h = int(m.group(1)), int(m.group(2))

    if None in (x, y, w, h):
        return None
    return x, y, w, h


def update_win_pos_if_changed(config_path: Path, ps1_path: Path) -> bool:
    """Su Ctrl+C: se posizione/dimensione correnti differiscono da quelle salvate,
    riscrive il json senza bisogno che l'utente lo cancelli o lo editi a mano."""
    if not ps1_path.exists():
        return False

    geometry = get_current_win_geometry(ps1_path)
    if geometry is None:
        return False
    x, y, w, h = geometry

    current: dict = {}
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8-sig") as f:
                current = json.load(f)
        except (OSError, ValueError):
            current = {}

    if (
        current.get("x-win-pos"),
        current.get("y-win-pos"),
        current.get("width"),
        current.get("height"),
    ) == (x, y, w, h):
        return False

    new_config = {"x-win-pos": x, "y-win-pos": y, "width": w, "height": h}
    try:
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(new_config, f, indent=4)
        return True
    except OSError:
        return False


_CONTEXT_REQUEST_RE = re.compile(r"context-request[-_ ]+")


def is_context_request(path: Path) -> bool:
    lower = path.name.lower()
    return bool(_CONTEXT_REQUEST_RE.search(lower)) and (lower.endswith(".md") or ".md." in lower)


def get_target_cmd(path: Path) -> Optional[Path]:
    if is_fromllm(path) or is_context_request(path):
        return PROCESS_CMD
    return None


def is_aistudio_candidate(path: Path) -> bool:
    return _aistudio is not None and _aistudio.is_candidate_name(path.name)


def is_watched(path: Path) -> bool:
    return get_target_cmd(path) is not None or is_aistudio_candidate(path)


def can_launch(path: Path) -> bool:
    """True se non abbiamo già lanciato di recente sullo stesso file."""
    last = _last_launch.get(path)
    if last is None:
        return True
    return (time.time() - last) >= COOLDOWN_SECONDS


def launch_cmd(cmd: Path, source_file: Path) -> None:
    if not cmd.exists():
        log.error("Cmd non trovato: %s", cmd)
        return

    log.info("Lancio %s per %s", cmd.name, source_file.name)

    creationflags = subprocess.CREATE_NEW_CONSOLE  # type: ignore[attr-defined]

    try:
        subprocess.Popen(
            ["cmd.exe", "/c", str(cmd)],
            cwd=str(CATSW_DIR),
            creationflags=creationflags,
            env=utf8_child_env(),
        )
        _last_launch[source_file] = time.time()
    except Exception as e:
        log.exception("Errore nel lancio di %s: %s", cmd.name, e)


def check_stability(path: Path) -> bool:
    if not path.exists() or not path.is_file():
        _pending.pop(path, None)
        _pending_time.pop(path, None)
        return False

    try:
        size = path.stat().st_size
    except OSError:
        return False

    now = time.time()
    prev_size = _pending.get(path)

    if prev_size is None or prev_size != size:
        _pending[path] = size
        _pending_time[path] = now
        return False

    if (now - _pending_time[path]) >= STABLE_SECONDS:
        return True
    return False


def _signature(path: Path) -> tuple[int, int]:
    st = path.stat()
    return (st.st_mtime_ns, st.st_size)


def _mark_stable(path: Path) -> None:
    try:
        _pending[path] = path.stat().st_size
    except OSError:
        return
    _pending_time[path] = time.time() - STABLE_SECONDS - 1


def try_process_aistudio(path: Path) -> None:
    if _aistudio is None:
        return

    ignored = _aistudio_ignored.get(path)
    if ignored is not None:
        sig, retry_at = ignored
        try:
            same = _signature(path) == sig
        except OSError:
            same = False
        if same and time.time() < retry_at:
            _pending.pop(path, None)
            _pending_time.pop(path, None)
            return

    if not check_stability(path):
        return
    _pending.pop(path, None)
    _pending_time.pop(path, None)

    try:
        results = _aistudio.process(DOWNLOADS)
    except Exception as exc:  # noqa: BLE001
        log.exception("[AISTUDIO] errore inatteso: %s", exc)
        results = []
        had_error = True
    else:
        had_error = False
    renamed = []
    for r in results:
        if r.error:
            had_error = True
            log.error("[AISTUDIO] %s -> %s: %s", r.source.name, r.target.name, r.error)
        else:
            log.info("[AISTUDIO] %s -> %s (duplicati rimossi: %d)", r.source.name, r.target.name, len(r.removed))
            renamed.append(r.target)

    # File rimasti (senza marker valido o con errore): non rielaborarli finche' non cambiano.
    retry_at = time.time() + COOLDOWN_SECONDS if had_error else float("inf")
    remaining = set(_aistudio.find_candidates(DOWNLOADS))
    for left in remaining:
        try:
            _aistudio_ignored[left] = (_signature(left), retry_at)
        except OSError:
            pass
        _pending.pop(left, None)
        _pending_time.pop(left, None)
    for stale in [p for p in _aistudio_ignored if p not in remaining]:
        del _aistudio_ignored[stale]

    # Il target rinominato e' gia' stabile: parte subito il flusso esistente.
    for target in renamed:
        _mark_stable(target)
        try_process(target)


def try_process(path: Path) -> None:
    if is_aistudio_candidate(path):
        try_process_aistudio(path)
        return

    cmd = get_target_cmd(path)
    if cmd is None:
        return

    if not can_launch(path):
        return

    if check_stability(path):
        launch_cmd(cmd, path)
        _pending.pop(path, None)
        _pending_time.pop(path, None)


# ---------------------------------------------------------------------------
# Scansione iniziale
# ---------------------------------------------------------------------------
def process_existing() -> None:
    log.info("Scansione file già presenti in Downloads...")
    try:
        for entry in list(DOWNLOADS.iterdir()):
            if entry.is_file() and is_watched(entry):
                log.info("File esistente trovato: %s", entry.name)
                _pending[entry] = entry.stat().st_size
                _pending_time[entry] = time.time() - STABLE_SECONDS - 1
                try_process(entry)
    except Exception as e:
        log.exception("Errore durante la scansione iniziale: %s", e)


# ---------------------------------------------------------------------------
# Watcher (watchdog se disponibile, altrimenti polling)
# ---------------------------------------------------------------------------
def run_with_watchdog() -> None:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler

    class Handler(FileSystemEventHandler):
        def on_created(self, event):
            if not event.is_directory:
                p = Path(event.src_path)
                if is_watched(p):
                    log.info("Nuovo file rilevato: %s", p.name)
                    try_process(p)

        def on_modified(self, event):
            if not event.is_directory:
                p = Path(event.src_path)
                if is_watched(p):
                    try_process(p)

        def on_moved(self, event):
            # Su Windows una rinomina (es. .crdownload -> nome finale) e' un evento di spostamento.
            if not event.is_directory:
                p = Path(event.dest_path)
                if is_watched(p):
                    log.info("File rinominato/spostato rilevato: %s", p.name)
                    try_process(p)

    observer = Observer()
    observer.schedule(Handler(), str(DOWNLOADS), recursive=False)
    observer.start()
    log.info("Watcher avviato (watchdog) su %s", DOWNLOADS)

    try:
        while True:
            try:
                for p in list(_pending.keys()):
                    try_process(p)
                time.sleep(0.5)
            except KeyboardInterrupt:
                update_win_pos_if_changed(WIN_POS_CONFIG, GET_WIN_POS_SCRIPT)
                log.info(
                    "Posizione e dimensione finestra aggiornata. "
                    "Se si vuole terminare il Watcher premere la x del bordo in alto a destra."
                )
                time.sleep(1)
    finally:
        observer.stop()
        observer.join()


def run_with_polling() -> None:
    log.info("Watcher avviato (polling) su %s", DOWNLOADS)
    known: Set[Path] = set()

    while True:
        try:
            current: Set[Path] = set()
            try:
                for entry in DOWNLOADS.iterdir():
                    if entry.is_file() and is_watched(entry):
                        current.add(entry)
                        if entry not in known:
                            log.info("Nuovo file rilevato: %s", entry.name)
                        try_process(entry)
            except Exception as e:
                log.warning("Errore durante il polling: %s", e)

            known = current
            time.sleep(1.0)
        except KeyboardInterrupt:
            update_win_pos_if_changed(WIN_POS_CONFIG, GET_WIN_POS_SCRIPT)
            log.info(
                "Posizione e dimensione finestra aggiornata. "
                "Se si vuole terminare il Watcher premere la x del bordo in alto a destra."
            )
            time.sleep(1)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    channel = get_channel_letter()
    version = get_turboai_version()
    print(f"{CLR_CYAN}=== from-llm-watcher V1.8 Avviato - TurboAI V{version} su Canale {channel} ==={CLR_RESET}")
    log.info("Cartella monitorata : %s", DOWNLOADS)
    log.info("Cartella .turbo-ai: %s", CATSW_DIR)
    log.info("Cmd unificato       : %s", PROCESS_CMD.name)
    log.info("Auto-rename AI Studio: %s", "attivo" if _aistudio is not None else "disattivato")
    log.info("💡 Per personalizzare posizione/dimensione: sposta e ridimensiona la finestra, poi premi Ctrl+C")

    if not DOWNLOADS.exists():
        log.error("Cartella Downloads non trovata: %s", DOWNLOADS)
        return 1

    if not PROCESS_CMD.exists():
        log.warning("process-from-llm.cmd non trovato – il watcher non potrà lanciare nulla")

    process_existing()

    try:
        run_with_watchdog()
    except ImportError:
        log.warning("watchdog non installato → uso polling (pip install watchdog consigliato)")
        run_with_polling()

    return 0


if __name__ == "__main__":
    sys.exit(main())
