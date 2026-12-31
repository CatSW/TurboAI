#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.14

from __future__ import annotations

import argparse
import importlib.util
import inspect
import math
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from downloads_path import get_downloads_path  # noqa: E402


# ---------------------------------------------------------------------------
# Path layout
# ---------------------------------------------------------------------------
def configure_utf8_stdio() -> None:
    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict")


TIMEOUT_RETURNCODE = 124


def _normalize_exclude_env(exclude_env: Iterable[str] | None) -> tuple[str, ...]:
    if exclude_env is None:
        return ()
    if isinstance(exclude_env, (str, bytes)):
        raise TypeError("exclude_env deve essere un iterabile di nomi variabili, non str/bytes.")
    return tuple(name for name in exclude_env if isinstance(name, str) and name)


def _validate_timeout_s(timeout_s: float | None) -> float | None:
    if timeout_s is None:
        return None
    if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)):
        raise ValueError("timeout_s non valido: atteso numero > 0 o None (bool non ammessi).")
    val = float(timeout_s)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError("timeout_s non valido: atteso numero finito > 0 o None.")
    return val


def utf8_child_env(exclude_env: Iterable[str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    excluded = _normalize_exclude_env(exclude_env)
    if excluded:
        if os.name == "nt":
            excluded_upper = {name.upper() for name in excluded}
            for key in [k for k in env if k.upper() in excluded_upper]:
                env.pop(key, None)
        else:
            excluded_set = set(excluded)
            for key in [k for k in env if k in excluded_set]:
                env.pop(key, None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def kill_process_tree(process: subprocess.Popen[Any], *, pgid: int | None = None) -> None:
    """Termina l'intero albero di processi del sottoprocesso figlio (riusabile su timeout o Ctrl+C)."""
    pid = getattr(process, "pid", None)
    if os.name == "nt":
        if isinstance(pid, int) and pid > 0:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                    timeout=10,
                )
            except (OSError, subprocess.SubprocessError):
                pass
        try:
            if process.poll() is None:
                process.kill()
        except OSError:
            pass
        return

    target_pgid = pgid
    if target_pgid is None and isinstance(pid, int) and pid > 0:
        try:
            target_pgid = os.getpgid(pid)
        except OSError:
            target_pgid = None
    if target_pgid is not None and target_pgid > 0:
        try:
            my_pgid = os.getpgrp()
        except OSError:
            my_pgid = None
        if target_pgid != my_pgid:
            try:
                os.killpg(target_pgid, signal.SIGKILL)
            except OSError:
                pass
    try:
        if process.poll() is None:
            process.kill()
    except OSError:
        pass


def _filter_supported_kwargs(
    fn: Callable[..., Any],
    extra_kwargs: dict[str, Any],
) -> dict[str, Any]:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return {}
    params = sig.parameters
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return dict(extra_kwargs)
    return {k: v for k, v in extra_kwargs.items() if k in params}


def _parse_boolish(raw: str) -> bool | None:
    """Return True/False for known values, None if invalid/empty."""
    if raw is None:
        return None
    val = raw.strip().lower()
    if not val:
        return None
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    return None


def _read_governance_base64(solution_root: Path) -> bool | None:
    gov_path = solution_root / ".ai-context" / "SOLUTION_GOVERNANCE.md"
    if not gov_path.is_file():
        return None
    try:
        text = gov_path.read_text(encoding="utf-8")
    except OSError:
        return None

    key_re = re.compile(
        r"ContextBundler_output_base64\s*[:=]\s*[`'\"]?([^\s`'\"]+)[`'\"]?",
        re.IGNORECASE,
    )
    for line in text.splitlines():
        m = key_re.search(line)
        if m:
            return _parse_boolish(m.group(1))
    return None


def resolve_base64_mode(solution_root: Path | None = None) -> tuple[bool, str]:
    env_val = os.environ.get("TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64")
    parsed = _parse_boolish(env_val) if env_val is not None else None
    if parsed is not None:
        return parsed, "env"

    if solution_root is None:
        artefacts = Path(__file__).resolve().parent
        solution_root = artefacts.parent.parent
    gov_val = _read_governance_base64(solution_root)
    if gov_val is not None:
        return gov_val, "governance"

    return False, "default"


configure_utf8_stdio()

ARTEFACTS_ROOT = Path(__file__).resolve().parent          # .../.turbo-ai/artifacts
UTILITY_ROOT = ARTEFACTS_ROOT.parent                      # .../.turbo-ai
SOLUTION_ROOT = UTILITY_ROOT.parent                       # root della solution
HISTORY_DIR = UTILITY_ROOT / "history"

CONTEXT_BUNDLER_EXE = ARTEFACTS_ROOT / "ContextBundler.exe"
PROCESS_ZIP_SCRIPT = ARTEFACTS_ROOT / "process-zip-and-scripts-from-llm.py"
PROCESS_C_CHANNEL_CMD = UTILITY_ROOT / "process-c-channel.cmd"
MOVE_TO_HISTORY_CMD = UTILITY_ROOT / "move-to-history.cmd"

# CLI reale verificato con `.turbo-ai/artifacts/ContextBundler.exe --help` (TID 3.2):
# returncode=1, stderr:
#   Uso: dotnet run -- <rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]
# Non esiste un flag --request: i path espliciti sono argomenti posizionali.

# ---------------------------------------------------------------------------
# Downloads + logging
# ---------------------------------------------------------------------------
DOWNLOADS_PATH = get_downloads_path()
TO_LLM_PATH = DOWNLOADS_PATH / "ToLlm.txt"


@dataclass
class ContextRequestResult:
    """Esito strutturato dell'elaborazione di una context-request tramite process_context_request()."""

    ok: bool
    returncode: int
    request_path: Path
    request_content: str | None = None
    output_lines: list[str] = field(default_factory=list)
    bundle_path: Path | None = None
    archived_request: Path | None = None
    base64_mode: bool = False
    base64_source: str = "default"
    command: list[str] = field(default_factory=list)
    error: str | None = None


def _resolve_log_target(log_file: Path | None, write_tolllm_log: bool) -> Path | None:
    """Ritorna il file di log effettivo oppure None se il logging su file e' disabilitato."""
    if not write_tolllm_log:
        return None
    if log_file is not None:
        return Path(log_file)
    return TO_LLM_PATH


def log(
    msg: str,
    *,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
) -> None:
    """Unico punto di scrittura log: print a console + callback + append su file (se abilitato)."""
    print(msg)
    if on_log is not None:
        on_log(msg)
    target = _resolve_log_target(log_file, write_tolllm_log)
    if target is not None:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8", newline="\n") as f:
            f.write(msg + "\n")


# ---------------------------------------------------------------------------
# Pattern e sanitizzazione
# ---------------------------------------------------------------------------
RE_CONTEXT = re.compile(
    r"context-request[-_ ]+([^\"'<>|?*]+\.md)",
    re.IGNORECASE,
)

RE_FROMLLM = re.compile(
    r"FromLlm[-_ ]+([^\"'<>|?*]+\.(?:py|ps1|zip))",
    re.IGNORECASE,
)

RE_FROMC = re.compile(
    r"FromC[-_ ]+([^\"'<>|?*]+\.py)",
    re.IGNORECASE,
)


def sanitize_name(original_name: str) -> str | None:
    # FromC-*.py → normalizzato a FromLlm-*.py (riusa il flusso standard)
    m = RE_FROMC.search(original_name)
    if m:
        return f"FromLlm-{m.group(1)}"

    m = RE_FROMLLM.search(original_name)
    if m:
        return f"FromLlm-{m.group(1)}"

    m = RE_CONTEXT.search(original_name)
    if m:
        return f"context-request-{m.group(1)}"

    return None


def is_context_request(name: str) -> bool:
    return name.lower().startswith("context-request-") and name.lower().endswith(".md")


def is_fromllm(name: str) -> bool:
    lower = name.lower()
    return lower.startswith("fromllm-") and lower.endswith((".py", ".ps1", ".zip"))


def is_fromc_original(original_name: str) -> bool:
    """True se il nome originale (prima del rename) era un FromC-*.py."""
    return RE_FROMC.search(original_name) is not None


def latest_by_mtime(paths: list[Path]) -> Path | None:
    if not paths:
        return None
    return max(paths, key=lambda p: p.stat().st_mtime)


# ---------------------------------------------------------------------------
# Archiviazione in history
# ---------------------------------------------------------------------------
def archive_to_history(
    file_path: Path,
    *,
    history_dir: Path | None = None,
    solution_root: Path | None = None,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
) -> Path:
    eff_solution_root = (solution_root if solution_root is not None else SOLUTION_ROOT).resolve()
    eff_history_dir = (
        Path(history_dir)
        if history_dir is not None
        else (HISTORY_DIR if solution_root is None else eff_solution_root / ".turbo-ai" / "history")
    )
    eff_history_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = eff_history_dir / f"{timestamp}-{file_path.name}"
    counter = 1
    while dest.exists():
        dest = eff_history_dir / f"{timestamp}-{counter}-{file_path.name}"
        counter += 1
    shutil.move(str(file_path), str(dest))
    try:
        display_path = str(dest.resolve().relative_to(eff_solution_root))
    except ValueError:
        display_path = str(dest.resolve())
    log(
        f"==> Archiviato in history: {display_path}",
        log_file=log_file,
        write_tolllm_log=write_tolllm_log,
        on_log=on_log,
    )
    return dest


# ---------------------------------------------------------------------------
# Esecuzione ContextBundler
# ---------------------------------------------------------------------------
_RE_BUNDLE_LINE_HINT = re.compile(
    r"(?:output|bundle|generat\w*|scritt\w*|salvat\w*|written|saved)[^\r\n]*?[:=]\s*[`'\"]?([^`'\"]+?\.(?:md|txt|b64))[`'\"]?\s*$",
    re.IGNORECASE,
)


def _detect_bundle_path(
    output_lines: list[str],
    *,
    base_dir: Path,
    exclude: set[Path] | None = None,
) -> Path | None:
    """Prova a individuare in modo conservativo un file bundle esistente dall'output del bundler."""
    excluded = {p.resolve() for p in (exclude or set())}
    for line in reversed(output_lines):
        m = _RE_BUNDLE_LINE_HINT.search(line.strip())
        if not m:
            continue
        raw = m.group(1).strip()
        if not raw:
            continue
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = base_dir / candidate
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in excluded:
            continue
        if resolved.is_file():
            return resolved
    return None


def _run_bundler_subprocess(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str],
    on_line: Callable[[str], None],
    *,
    timeout_s: float | None = None,
    stdin_devnull: bool = False,
) -> int:
    eff_timeout = _validate_timeout_s(timeout_s)
    popen_kwargs: dict[str, Any] = {
        "cwd": str(cwd),
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "bufsize": 1,
        "env": env,
    }
    if stdin_devnull:
        popen_kwargs["stdin"] = subprocess.DEVNULL
    if eff_timeout is not None:
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            popen_kwargs["start_new_session"] = True

    process = subprocess.Popen(cmd, **popen_kwargs)
    pgid: int | None = process.pid if (eff_timeout is not None and os.name != "nt") else None
    timed_out = False
    returncode = 1
    reader: threading.Thread | None = None

    try:
        assert process.stdout is not None
        if eff_timeout is None:
            for raw_line in process.stdout:
                on_line(raw_line.rstrip("\r\n"))
            process.wait()
            returncode = process.returncode if process.returncode is not None else 1
        else:
            line_queue: queue.Queue[str | None] = queue.Queue()

            def _reader() -> None:
                try:
                    assert process.stdout is not None
                    for raw_line in process.stdout:
                        line_queue.put(raw_line.rstrip("\r\n"))
                except (OSError, ValueError):
                    pass
                finally:
                    line_queue.put(None)

            reader = threading.Thread(target=_reader, daemon=True)
            reader.start()
            deadline = time.monotonic() + eff_timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    break
                try:
                    item = line_queue.get(timeout=min(remaining, 0.2))
                except queue.Empty:
                    continue
                if item is None:
                    break
                on_line(item)

            if not timed_out:
                remaining = max(0.0, deadline - time.monotonic())
                try:
                    process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    timed_out = True
                else:
                    returncode = process.returncode if process.returncode is not None else 1

            if timed_out:
                kill_process_tree(process, pgid=pgid)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        process.kill()
                    except OSError:
                        pass
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        pass
                while True:
                    try:
                        extra = line_queue.get_nowait()
                    except queue.Empty:
                        break
                    if extra is not None:
                        on_line(extra)
                on_line(
                    f"TIMEOUT: ContextBundler interrotto dopo {eff_timeout:g}s; "
                    "albero processi terminato."
                )
                returncode = TIMEOUT_RETURNCODE
    except BaseException:
        kill_process_tree(process, pgid=pgid)
        try:
            process.wait(timeout=5)
        except (subprocess.TimeoutExpired, OSError):
            pass
        raise
    finally:
        if reader is not None:
            reader.join(timeout=1.5)
        if process.stdout is not None and (reader is None or not reader.is_alive()):
            try:
                process.stdout.close()
            except OSError:
                pass

    return returncode


def process_context_request(
    request_path: Path,
    *,
    solution_root: Path | None = None,
    utility_root: Path | None = None,
    output_path: Path | None = None,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    bundler_exe: Path | None = None,
    bundler_runner: Callable[..., int] | None = None,
    archive_request: bool = False,
    on_log: Callable[[str], None] | None = None,
    exclude_env: Iterable[str] | None = None,
    timeout_s: float | None = None,
    stdin_devnull: bool = False,
) -> ContextRequestResult:
    """
    Elabora una context-request esplicita invocando ContextBundler.exe con il contratto CLI
    posizionale verificato:
        ContextBundler.exe <rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]

    Contratto bundler_runner (opzionale, per test/mock):
        bundler_runner(cmd: list[str], cwd: Path, env: dict[str, str], on_line: Callable[[str], None]) -> int

    Contratto log (allineato a process-zip-and-scripts-from-llm.py):
    - write_tolllm_log=True e log_file fornito -> scrive solo su log_file
    - write_tolllm_log=True e log_file=None -> scrive su TO_LLM_PATH
    - write_tolllm_log=False -> nessuna scrittura su file (output_lines e on_log restano attivi)

    Guardrail opzionali sottoprocesso (default invariati per AB/B/C):
    - exclude_env: nomi di variabili d'ambiente escluse dal processo figlio.
    - timeout_s: timeout wall-clock in secondi (su scadenza termina l'albero processi e ritorna 124).
    - stdin_devnull: se True imposta stdin=subprocess.DEVNULL per il processo figlio.
    """
    eff_timeout = _validate_timeout_s(timeout_s)
    eff_exclude = _normalize_exclude_env(exclude_env)
    req_path = Path(request_path)
    eff_solution_root = (solution_root if solution_root is not None else SOLUTION_ROOT).resolve()
    eff_utility_root = (
        Path(utility_root).resolve()
        if utility_root is not None
        else (UTILITY_ROOT if solution_root is None else eff_solution_root / ".turbo-ai")
    )
    eff_output_path = Path(output_path) if output_path is not None else None
    exe = Path(bundler_exe) if bundler_exe is not None else CONTEXT_BUNDLER_EXE
    output_lines: list[str] = []

    def _log(msg: str) -> None:
        log(msg, log_file=log_file, write_tolllm_log=write_tolllm_log, on_log=on_log)

    def _emit_line(line: str) -> None:
        output_lines.append(line)
        _log(line)

    if not req_path.is_file():
        err = f"Context request non trovata o non valida: {req_path}"
        _log(f"ERRORE: {err}")
        return ContextRequestResult(
            ok=False,
            returncode=1,
            request_path=req_path,
            output_lines=output_lines,
            error=err,
        )

    # Il contenuto va letto ORA: ContextBundler.exe puo' consumare/spostare il file.
    request_content: str | None = None
    try:
        request_content = req_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        _log(f"WARNING: impossibile leggere il contenuto di {req_path.name} prima dell'esecuzione: {exc}")

    to_base64, base64_source = resolve_base64_mode(eff_solution_root)

    if bundler_runner is None and not exe.is_file():
        err = f"ContextBundler.exe non trovato in {exe}"
        _log(f"ERRORE: {err}")
        return ContextRequestResult(
            ok=False,
            returncode=1,
            request_path=req_path,
            request_content=request_content,
            output_lines=output_lines,
            base64_mode=to_base64,
            base64_source=base64_source,
            error=err,
        )

    cmd = [str(exe), str(eff_solution_root), str(req_path)]
    if eff_output_path is not None:
        cmd.append(str(eff_output_path))
    if to_base64:
        cmd.append("--base64")

    _log(
        f"==> Lancio ContextBundler: {exe.name}  "
        f"(request={req_path}, base64={to_base64}, source={base64_source})"
    )

    env = utf8_child_env(exclude_env=eff_exclude)
    req_resolved = req_path.resolve()
    error: str | None = None
    try:
        if bundler_runner is None:
            returncode = int(
                _run_bundler_subprocess(
                    cmd,
                    eff_utility_root,
                    env,
                    _emit_line,
                    timeout_s=eff_timeout,
                    stdin_devnull=stdin_devnull,
                )
            )
        else:
            extra_kwargs = (
                _filter_supported_kwargs(
                    bundler_runner,
                    {"timeout_s": eff_timeout, "stdin_devnull": stdin_devnull},
                )
                if (eff_timeout is not None or stdin_devnull)
                else {}
            )
            returncode = int(bundler_runner(cmd, eff_utility_root, env, _emit_line, **extra_kwargs))
    except Exception as exc:
        error = str(exc)
        _log(f"ERRORE durante l'esecuzione di ContextBundler: {exc}")
        returncode = 1

    bundle_path: Path | None = None
    if eff_output_path is not None:
        if eff_output_path.is_file():
            bundle_path = eff_output_path.resolve()
    else:
        excluded: set[Path] = {req_resolved}
        log_target = _resolve_log_target(log_file, write_tolllm_log)
        if log_target is not None:
            excluded.add(log_target.resolve())
        bundle_path = _detect_bundle_path(
            output_lines,
            base_dir=eff_utility_root,
            exclude=excluded,
        )

    archived_request: Path | None = None
    if archive_request:
        if req_path.exists():
            archived_request = archive_to_history(
                req_path,
                history_dir=eff_utility_root / "history",
                solution_root=eff_solution_root,
                log_file=log_file,
                write_tolllm_log=write_tolllm_log,
                on_log=on_log,
            )
        else:
            _log("==> Il file non è più presente (gestito da ContextBundler).")

    if error is None and returncode != 0:
        if (
            eff_timeout is not None
            and returncode == TIMEOUT_RETURNCODE
            and any("TIMEOUT:" in line for line in output_lines)
        ):
            error = (
                f"ContextBundler terminato per timeout dopo {eff_timeout:g}s "
                f"(exit code {returncode})."
            )
        else:
            error = f"ContextBundler terminato con exit code {returncode}."

    return ContextRequestResult(
        ok=(returncode == 0 and error is None),
        returncode=returncode,
        request_path=req_path,
        request_content=request_content,
        output_lines=output_lines,
        bundle_path=bundle_path,
        archived_request=archived_request,
        base64_mode=to_base64,
        base64_source=base64_source,
        command=cmd,
        error=error,
    )


def run_context_bundler(
    *,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
) -> int:
    """Flusso storico senza argomenti posizionali (preserva comportamento Downloads)."""
    def _log(msg: str) -> None:
        log(msg, log_file=log_file, write_tolllm_log=write_tolllm_log, on_log=on_log)

    if not CONTEXT_BUNDLER_EXE.exists():
        _log(f"ERRORE: ContextBundler.exe non trovato in {CONTEXT_BUNDLER_EXE}")
        return 1

    to_base64, source = resolve_base64_mode(SOLUTION_ROOT)
    cmd = [str(CONTEXT_BUNDLER_EXE)]
    if to_base64:
        cmd.append("--base64")

    _log(f"==> Lancio ContextBundler: {CONTEXT_BUNDLER_EXE.name}  (base64={to_base64}, source={source})")
    try:
        result = subprocess.run(
            cmd,
            cwd=str(UTILITY_ROOT),
            check=False,
            env=utf8_child_env(),
        )
        return result.returncode
    except Exception as exc:
        _log(f"ERRORE durante l'esecuzione di ContextBundler: {exc}")
        return 1


# ---------------------------------------------------------------------------
# Delega a process-zip-and-scripts-from-llm.py
# ---------------------------------------------------------------------------
def _load_process_zip_module(script_path: Path | None = None) -> ModuleType:
    target = Path(script_path) if script_path is not None else PROCESS_ZIP_SCRIPT
    if not target.is_file():
        raise FileNotFoundError(f"{target.name} non trovato in {target.parent}")
    module_name = "tai_process_zip_and_scripts_from_llm"
    spec = importlib.util.spec_from_file_location(module_name, target)
    if spec is None or spec.loader is None:
        raise ImportError(f"Impossibile creare spec import per {target}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


def run_process_zip_and_scripts(
    *,
    zip_path: Path | None = None,
    solution_root: Path | None = None,
    history_dir: Path | None = None,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
    process_zip_script: Path | None = None,
    exclude_env: Iterable[str] | None = None,
    timeout_s: float | None = None,
    stdin_devnull: bool = False,
) -> int:
    """
    Quando zip_path e' noto, carica process-zip-and-scripts-from-llm.py via importlib
    ed invoca direttamente process_zip_file(zip_path, ...) senza subprocess ne' scansione
    di Downloads. Senza zip_path (script standalone FromLlm-*.{py|ps1}) mantiene la
    delega storica via subprocess propagando eventuali flag di log.
    """
    target_script = Path(process_zip_script) if process_zip_script is not None else PROCESS_ZIP_SCRIPT

    def _log(msg: str) -> None:
        log(msg, log_file=log_file, write_tolllm_log=write_tolllm_log, on_log=on_log)

    if not target_script.exists():
        _log(f"ERRORE: {target_script.name} non trovato")
        return 1

    if zip_path is not None:
        _log(f"==> Delega esplicita ZIP a {target_script.name}: {zip_path}")
        try:
            mod = _load_process_zip_module(target_script)
            process_zip_file = getattr(mod, "process_zip_file", None)
            if not callable(process_zip_file):
                raise AttributeError(f"{target_script.name} non espone process_zip_file()")
            eff_timeout = _validate_timeout_s(timeout_s)
            eff_exclude = _normalize_exclude_env(exclude_env)
            extra_kwargs: dict[str, Any] = {}
            if eff_exclude:
                extra_kwargs["exclude_env"] = eff_exclude
            if eff_timeout is not None:
                extra_kwargs["timeout_s"] = eff_timeout
            if stdin_devnull:
                extra_kwargs["stdin_devnull"] = True
            if extra_kwargs:
                extra_kwargs = _filter_supported_kwargs(process_zip_file, extra_kwargs)
            result = process_zip_file(
                Path(zip_path),
                solution_root=solution_root,
                history_dir=history_dir,
                log_file=log_file,
                write_tolllm_log=write_tolllm_log,
                on_log=on_log,
                **extra_kwargs,
            )
            return int(result.returncode)
        except Exception as exc:
            _log(f"ERRORE durante la delega ZIP a {target_script.name}: {exc}")
            return 1

    _log(f"==> Delega a {target_script.name}...")
    cmd = [sys.executable, str(target_script)]
    if log_file is not None:
        cmd.extend(["--log-file", str(log_file)])
    if not write_tolllm_log:
        cmd.append("--no-tolllm-log")
    env = utf8_child_env()
    env["TURBOAI_ORCHESTRATED"] = "1"
    result = subprocess.run(cmd, cwd=str(target_script.parent), check=False, env=env)
    return result.returncode


def run_cmd_file(
    cmd_path: Path,
    *,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
) -> int:
    """Esegue un .cmd in UTILITY_ROOT e restituisce l'exit code."""
    def _log(msg: str) -> None:
        log(msg, log_file=log_file, write_tolllm_log=write_tolllm_log, on_log=on_log)

    if not cmd_path.exists():
        _log(f"ERRORE: {cmd_path.name} non trovato in {cmd_path.parent}")
        return 1
    _log(f"==> Lancio {cmd_path.name}...")
    try:
        result = subprocess.run(
            ["cmd.exe", "/c", str(cmd_path)],
            cwd=str(UTILITY_ROOT),
            check=False,
            env=utf8_child_env(),
        )
        return result.returncode
    except Exception as exc:
        _log(f"ERRORE durante l'esecuzione di {cmd_path.name}: {exc}")
        return 1


# ---------------------------------------------------------------------------
# CLI e Main
# ---------------------------------------------------------------------------
def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Orchestratore unificato process-from-llm (context-request, FromLlm, FromC)."
    )
    parser.add_argument(
        "--request",
        dest="request_path",
        type=Path,
        default=None,
        help="Path esplicito della context-request da passare a ContextBundler.exe.",
    )
    parser.add_argument(
        "--zip",
        dest="zip_path",
        type=Path,
        default=None,
        help="Path esplicito dello ZIP da processare via process_zip_file() (bypassa scansione Downloads).",
    )
    parser.add_argument(
        "--log-file",
        dest="log_file",
        type=Path,
        default=None,
        help="Path esplicito del file di log alternativo a Downloads/ToLlm.txt.",
    )
    parser.add_argument(
        "--no-tolllm-log",
        dest="no_tolllm_log",
        action="store_true",
        default=False,
        help="Disabilita ogni scrittura su file di log (mantiene output console e cattura in memoria).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.request_path is not None and args.zip_path is not None:
        print("ERRORE: --request e --zip non possono essere specificati insieme.", file=sys.stderr)
        return 2

    write_tolllm_log = not args.no_tolllm_log
    log_file: Path | None = args.log_file
    log_target = _resolve_log_target(log_file, write_tolllm_log)

    def _log(msg: str) -> None:
        log(msg, log_file=log_file, write_tolllm_log=write_tolllm_log)

    if log_target is not None:
        log_target.parent.mkdir(parents=True, exist_ok=True)
        log_target.write_text("", encoding="utf-8", newline="\n")

    _log("=== process-from-llm v1.14 - orchestratore unificato + FromC ===")
    _log(f"Esecuzione avviata: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    _log(f"Solution Root : {SOLUTION_ROOT}")
    _log(f"Utility Root  : {UTILITY_ROOT}")

    if args.request_path is not None:
        _log(f"==> Modalita' esplicita --request: {args.request_path}")
        result = process_context_request(
            args.request_path,
            solution_root=SOLUTION_ROOT,
            utility_root=UTILITY_ROOT,
            log_file=log_file,
            write_tolllm_log=write_tolllm_log,
            archive_request=False,
        )
        if result.request_content is not None:
            _log("==> Contenuto context-request:")
            _log(result.request_content)
        if result.returncode != 0:
            _log(f"==> Elaborazione terminata con exit code {result.returncode}.")
        _log("==> Esecuzione completata.")
        return result.returncode

    if args.zip_path is not None:
        _log(f"==> Modalita' esplicita --zip: {args.zip_path}")
        exit_code = run_process_zip_and_scripts(
            zip_path=args.zip_path,
            solution_root=SOLUTION_ROOT,
            history_dir=HISTORY_DIR,
            log_file=log_file,
            write_tolllm_log=write_tolllm_log,
        )
        if exit_code != 0:
            _log(f"==> Elaborazione terminata con exit code {exit_code}.")
        _log("==> Esecuzione completata.")
        return exit_code

    _log(f"Downloads     : {DOWNLOADS_PATH}")

    candidates: list[Path] = []
    try:
        for entry in DOWNLOADS_PATH.iterdir():
            if not entry.is_file():
                continue
            if sanitize_name(entry.name) is not None:
                candidates.append(entry)
    except Exception as exc:
        _log(f"ERRORE durante la scansione di Downloads: {exc}")
        return 1

    if not candidates:
        err = (
            f"Nessun file context-request-*.md, FromLlm-*.{{py|ps1|zip}} "
            f"o FromC-*.py trovato in {DOWNLOADS_PATH}."
        )
        _log(f"ERRORE: {err}")
        return 1

    latest = latest_by_mtime(candidates)
    assert latest is not None
    original_name = latest.name
    _log(f"==> File più recente selezionato: {original_name}")

    # Flag: era un FromC-*.py? (serve per le post-azioni)
    was_fromc = is_fromc_original(original_name)

    clean_name = sanitize_name(original_name)
    assert clean_name is not None

    working_file = latest
    if latest.name != clean_name:
        dest = DOWNLOADS_PATH / clean_name
        if dest.exists():
            _log(f"WARNING: destinazione di rename già esistente ({dest.name}), sovrascrivo.")
            dest.unlink()
        if was_fromc:
            _log(f"==> FromC rilevato → rinomino '{original_name}' → '{clean_name}' (flusso FromLlm)")
        else:
            _log(f"WARNING: nome adornato rilevato → rinomino '{original_name}' → '{clean_name}'")
        latest.rename(dest)
        working_file = dest
    else:
        _log(f"==> Nome già canonico: {working_file.name}")

    exit_code = 0
    try:
        if is_context_request(working_file.name):
            # Il contenuto va letto ORA: ContextBundler.exe consuma/sposta
            # il file da Downloads durante la propria esecuzione, quindi
            # dopo la chiamata non e' piu' garantito poterlo rileggere.
            context_request_content: str | None = None
            try:
                context_request_content = working_file.read_text(encoding="utf-8")
            except OSError as exc:
                _log(f"WARNING: impossibile leggere il contenuto di {working_file.name} prima dell'esecuzione: {exc}")

            _log("==> Categoria A (context-request) → ContextBundler")
            exit_code = run_context_bundler(
                log_file=log_file,
                write_tolllm_log=write_tolllm_log,
            )
            if working_file.exists():
                archive_to_history(
                    working_file,
                    log_file=log_file,
                    write_tolllm_log=write_tolllm_log,
                )
            else:
                _log("==> Il file non è più in Downloads (gestito da ContextBundler).")

            if context_request_content is not None:
                _log("==> Contenuto context-request:")
                _log(context_request_content)
        elif is_fromllm(working_file.name):
            _log("==> Categoria B (FromLlm artifact) → process-zip-and-scripts-from-llm")
            explicit_zip = working_file if working_file.name.lower().endswith(".zip") else None
            exit_code = run_process_zip_and_scripts(
                zip_path=explicit_zip,
                solution_root=(SOLUTION_ROOT if explicit_zip is not None else None),
                history_dir=(HISTORY_DIR if explicit_zip is not None else None),
                log_file=log_file,
                write_tolllm_log=write_tolllm_log,
            )
            if working_file.exists():
                archive_to_history(
                    working_file,
                    log_file=log_file,
                    write_tolllm_log=write_tolllm_log,
                )
            else:
                _log("==> Il file non è più in Downloads (già gestito dallo script interno).")

            # Post-azioni solo per FromC e solo su successo (fail-fast)
            if was_fromc and exit_code == 0:
                _log("==> FromC: avvio post-azioni (process-c-channel + move-to-history)")
                rc1 = run_cmd_file(
                    PROCESS_C_CHANNEL_CMD,
                    log_file=log_file,
                    write_tolllm_log=write_tolllm_log,
                )
                if rc1 != 0:
                    _log(f"==> process-c-channel.cmd terminato con exit code {rc1} (fail-fast)")
                    exit_code = rc1
                else:
                    rc2 = run_cmd_file(
                        MOVE_TO_HISTORY_CMD,
                        log_file=log_file,
                        write_tolllm_log=write_tolllm_log,
                    )
                    if rc2 != 0:
                        _log(f"==> move-to-history.cmd terminato con exit code {rc2}")
                        exit_code = rc2
                    else:
                        _log("==> Post-azioni FromC completate con successo")
            elif was_fromc and exit_code != 0:
                _log("==> FromC: script fallito → post-azioni saltate (fail-fast)")
        else:
            _log(f"ERRORE: nome non riconosciuto dopo sanitizzazione: {working_file.name}")
            exit_code = 1
    except Exception as exc:
        _log(f"ERRORE durante l'elaborazione: {exc}")
        exit_code = 1

    if exit_code != 0:
        _log(f"==> Elaborazione terminata con exit code {exit_code}.")
    _log("==> Esecuzione completata.")
    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        try:
            parsed, _ = build_arg_parser().parse_known_args(sys.argv[1:])
            log(
                f"ERRORE non gestito: {exc}",
                log_file=parsed.log_file,
                write_tolllm_log=not parsed.no_tolllm_log,
            )
        except BaseException:
            print(f"ERRORE non gestito: {exc}", file=sys.stderr)
        sys.exit(1)