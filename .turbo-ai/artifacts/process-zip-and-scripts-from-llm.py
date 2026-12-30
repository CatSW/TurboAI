#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.10
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from downloads_path import get_downloads_path  # noqa: E402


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

ZIP_PATTERN = "FromLlm-*.zip"
SCRIPT_PATTERNS = ("FromLlm-*.ps1", "FromLlm-*.py")

ARTEFACTS_ROOT = Path(__file__).resolve().parent
SCRIPT_DIR = ARTEFACTS_ROOT.parent  # .turbo-ai
SOLUTION_ROOT = SCRIPT_DIR.parent
HISTORY_DIR = SCRIPT_DIR / "history"
TEMP_DIR = SCRIPT_DIR / "temp"


DOWNLOADS_PATH = get_downloads_path()
TO_LLM_PATH = DOWNLOADS_PATH / "ToLlm.txt"


@dataclass
class ZipProcessResult:
    """Esito strutturato dell'elaborazione di un file ZIP tramite process_zip_file()."""

    ok: bool
    returncode: int
    zip_path: Path
    archived_zip: Path | None = None
    members: list[str] = field(default_factory=list)
    extracted_files: list[str] = field(default_factory=list)
    declared_script: str | None = None
    script_executed: bool = False
    script_removed: bool = False
    touched_count: int = 0
    output_lines: list[str] = field(default_factory=list)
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


def latest_by_mtime(paths: list[Path]) -> Path | None:
    if not paths:
        return None
    return max(paths, key=lambda p: p.stat().st_mtime)


def run_and_capture(
    cmd: list[str],
    cwd: Path,
    *,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
    output_lines: list[str] | None = None,
) -> int:
    """Esegue cmd catturando sempre stdout/stderr in memoria (output_lines) e,
    se il logging su file e' abilitato, inoltra al target (log_file o TO_LLM_PATH)
    prevenendo duplicazioni se lo script figlio scrive direttamente sul file."""
    target = _resolve_log_target(log_file, write_tolllm_log)
    pre_bytes = target.read_bytes() if (target is not None and target.exists()) else b""
    expected_size = len(pre_bytes)
    external_write = False
    captured: list[str] = []
    env = utf8_child_env()
    env["TURBOAI_TO_LLM_MANAGED"] = "1"

    if target is not None:
        target.parent.mkdir(parents=True, exist_ok=True)

    with subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=env,
    ) as process:
        assert process.stdout is not None
        for raw_line in process.stdout:
            line = raw_line.rstrip("\r\n")
            captured.append(line)
            if output_lines is not None:
                output_lines.append(line)
            print(line)
            if on_log is not None:
                on_log(line)
            if target is not None:
                try:
                    cur_size = target.stat().st_size if target.exists() else 0
                except OSError:
                    cur_size = -1
                if cur_size != expected_size:
                    external_write = True
                if not external_write:
                    with target.open("a", encoding="utf-8", newline="\n") as f:
                        f.write(line + "\n")
                    try:
                        expected_size = target.stat().st_size
                    except OSError:
                        external_write = True
        process.wait()
        returncode = process.returncode

    if target is not None:
        if not external_write:
            try:
                cur_bytes = target.read_bytes() if target.exists() else b""
                if len(cur_bytes) != expected_size or not cur_bytes.startswith(pre_bytes):
                    external_write = True
            except OSError:
                external_write = True

        if external_write and captured:
            eol = "\r\n" if b"\r\n" in pre_bytes or sys.platform == "win32" else "\n"
            body_bytes = ("\n".join(captured) + "\n").replace("\n", eol).encode("utf-8")
            target.write_bytes(pre_bytes + body_bytes)

    return returncode


def invoke_llm_script(
    script: Path,
    target_location: Path,
    *,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
    output_lines: list[str] | None = None,
) -> int:
    log(
        f"==> Esecuzione script LLM: {script.name}...",
        log_file=log_file,
        write_tolllm_log=write_tolllm_log,
        on_log=on_log,
    )
    if script.suffix == ".py":
        cmd = [sys.executable, str(script)]
    else:
        cmd = ["pwsh.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)]
    return run_and_capture(
        cmd,
        cwd=target_location,
        log_file=log_file,
        write_tolllm_log=write_tolllm_log,
        on_log=on_log,
        output_lines=output_lines,
    )


def archive_zip_to_history(
    src_zip: Path,
    *,
    history_dir: Path | None = None,
    solution_root: Path | None = None,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
) -> Path:
    """
    Sposta lo ZIP in history_dir (default: HISTORY_DIR se solution_root e' None,
    altrimenti solution_root/.turbo-ai/history) aggiungendo -YYYYMMDD-HHMMSS prima di .zip.
    In caso di collisione sullo stesso secondo aggiunge un suffisso numerico deterministico
    senza sovrascrivere. Ritorna il path dell'archivio preservato.
    """
    eff_solution_root = (solution_root if solution_root is not None else SOLUTION_ROOT).resolve()
    eff_history_dir = (
        Path(history_dir)
        if history_dir is not None
        else (HISTORY_DIR if solution_root is None else eff_solution_root / ".turbo-ai" / "history")
    )
    eff_history_dir.mkdir(parents=True, exist_ok=True)
    # Preserve canonical base name (stem) and insert timestamp before .zip
    stem = src_zip.stem  # e.g. FromLlm-foo
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = eff_history_dir / f"{stem}-{timestamp}.zip"
    counter = 1
    while candidate.exists():
        candidate = eff_history_dir / f"{stem}-{timestamp}-{counter}.zip"
        counter += 1
    shutil.move(str(src_zip), str(candidate))
    try:
        display_path = str(candidate.resolve().relative_to(eff_solution_root))
    except ValueError:
        display_path = str(candidate.resolve())
    log(
        f"==> ZIP archiviato in history (T1.1): {display_path}",
        log_file=log_file,
        write_tolllm_log=write_tolllm_log,
        on_log=on_log,
    )
    return candidate


def _validate_single_member_name(name: str, root_resolved: Path) -> None:
    if "\x00" in name:
        raise ValueError(f"ZIP entry rifiutata (carattere nullo): {name!r}")

    norm = name.replace("\\", "/")
    if not norm:
        return

    # Absolute paths (Unix, UNC o backslash radice) e drive letter Windows
    if norm.startswith("/") or (len(norm) >= 2 and norm[1] == ":"):
        raise ValueError(f"ZIP entry rifiutata (path assoluto): {name!r}")

    # Pure directory markers (trailing slash)
    if norm.endswith("/"):
        check_name = norm.rstrip("/")
        if not check_name:
            return
    else:
        check_name = norm

    # Explicit traversal sequences dopo normalizzazione '\' -> '/'
    parts = [p for p in check_name.split("/") if p]
    if ".." in parts:
        raise ValueError(f"ZIP entry rifiutata (traversal '..'): {name!r}")

    # Resolve and ensure still under solution root
    try:
        target = (root_resolved / check_name).resolve()
    except (OSError, ValueError) as exc:
        raise ValueError(f"ZIP entry rifiutata (risoluzione fallita): {name!r} ({exc})") from exc

    try:
        target.relative_to(root_resolved)
    except ValueError:
        raise ValueError(
            f"ZIP entry rifiutata (destinazione fuori dalla solution root): {name!r} -> {target}"
        )


def validate_zip_members(
    members: list[str],
    solution_root: Path,
    infos: list[zipfile.ZipInfo] | None = None,
) -> None:
    """
    T1.2: normalizza '\\' -> '/', rifiuta path assoluti, drive letter,
    traversal (..), caratteri nulli, entry symlink (se infos e' fornito)
    e destinazioni che risolvono fuori dalla solution root.
    Solleva ValueError con messaggio esplicito. Non modifica i member names.
    """
    root_resolved = solution_root.resolve()
    seen: set[str] = set()

    if infos is not None:
        for info in infos:
            if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError(
                    f"ZIP entry rifiutata (symlink non consentito): {info.filename!r}"
                )
            _validate_single_member_name(info.filename, root_resolved)
            seen.add(info.filename)

    for name in members:
        if name in seen:
            continue
        _validate_single_member_name(name, root_resolved)


def find_zip_declared_script(members: list[str]) -> str | None:
    """
    T2.1: individua esattamente 0 o 1 script operativo dichiarato dallo ZIP.
    Path attesi (separatori / o \\ normalizzati):
      .turbo-ai/temp/FromLlm-*.py
      .turbo-ai/temp/FromLlm-*.ps1
    Se ne trova piu' di uno solleva ValueError.
    Ritorna il path relativo normalizzato con / oppure None.
    """
    matches: list[str] = []
    for raw in members:
        norm = raw.replace("\\", "/")
        if norm.endswith("/"):
            continue
        # Accetta solo sotto .turbo-ai/temp/
        lower = norm.lower()
        if not lower.startswith(".turbo-ai/temp/"):
            continue
        name = Path(norm).name
        if not name.lower().startswith("fromllm-"):
            continue
        if name.lower().endswith((".py", ".ps1")):
            matches.append(norm)
    if len(matches) > 1:
        raise ValueError(
            f"ZIP dichiara {len(matches)} script operativi (max 1 consentito): {matches}"
        )
    return matches[0] if matches else None


def process_zip_file(
    zip_path: Path,
    *,
    solution_root: Path | None = None,
    history_dir: Path | None = None,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    on_log: Callable[[str], None] | None = None,
) -> ZipProcessResult:
    """
    Processa uno ZIP esplicito: verifica esistenza e leggibilita', archivia in
    history_dir, valida entry (incl. symlink/backslash/traversal/max 1 script),
    estrae in solution_root, aggiorna mtime (T4.1), esegue l'eventuale script
    dichiarato catturando sempre stdout/stderr in output_lines e lo elimina nel
    blocco finally (T2.3).

    Contratto log:
    - write_tolllm_log=True e log_file fornito -> scrive solo su log_file
    - write_tolllm_log=True e log_file=None -> scrive su TO_LLM_PATH
    - write_tolllm_log=False -> nessuna scrittura su file (output_lines e on_log restano attivi)
    """
    src_zip = Path(zip_path)
    eff_solution_root = (solution_root if solution_root is not None else SOLUTION_ROOT).resolve()
    eff_history_dir = (
        Path(history_dir)
        if history_dir is not None
        else (HISTORY_DIR if solution_root is None else eff_solution_root / ".turbo-ai" / "history")
    )

    def _log(msg: str) -> None:
        log(msg, log_file=log_file, write_tolllm_log=write_tolllm_log, on_log=on_log)

    if not src_zip.is_file():
        err = f"ZIP non trovato o non valido: {src_zip}"
        _log(f"ERRORE: {err}")
        return ZipProcessResult(ok=False, returncode=1, zip_path=src_zip, error=err)

    try:
        with zipfile.ZipFile(src_zip) as zf:
            zf.infolist()
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        err = f"ZIP illeggibile o corrotto ({src_zip}): {exc}"
        _log(f"ERRORE: {err}")
        return ZipProcessResult(ok=False, returncode=1, zip_path=src_zip, error=err)

    _log(f"==> Zip selezionato: {src_zip}")
    archived_zip = archive_zip_to_history(
        src_zip,
        history_dir=eff_history_dir,
        solution_root=eff_solution_root,
        log_file=log_file,
        write_tolllm_log=write_tolllm_log,
        on_log=on_log,
    )

    _log("==> Validazione entry ZIP (T1.2)...")
    members: list[str] = []
    declared_script_rel: str | None = None
    with zipfile.ZipFile(archived_zip) as zf:
        infos = zf.infolist()
        members = [info.filename for info in infos]
        try:
            validate_zip_members(members, eff_solution_root, infos=infos)
        except ValueError as exc:
            _log(f"ERRORE validazione ZIP: {exc}")
            _log("==> ZIP lasciato in history per ispezione. Nessuna estrazione eseguita.")
            return ZipProcessResult(
                ok=False,
                returncode=1,
                zip_path=src_zip,
                archived_zip=archived_zip,
                members=members,
                error=str(exc),
            )
        _log(f"==> Validazione OK ({len(members)} entry).")

        # T2.1: individua lo script dichiarato PRIMA dell'estrazione
        try:
            declared_script_rel = find_zip_declared_script(members)
        except ValueError as exc:
            _log(f"ERRORE inventario script ZIP: {exc}")
            _log("==> ZIP lasciato in history per ispezione. Nessuna estrazione eseguita.")
            return ZipProcessResult(
                ok=False,
                returncode=1,
                zip_path=src_zip,
                archived_zip=archived_zip,
                members=members,
                error=str(exc),
            )
        if declared_script_rel:
            _log(f"==> Script dichiarato dall'inventario ZIP: {declared_script_rel}")
        else:
            _log("==> Nessuno script operativo dichiarato dall'inventario ZIP.")

        _log("==> Estraggo il contenuto dall'archivio preservato...")
        zf.extractall(eff_solution_root)

    # T4.1: forza timestamp correnti sui file estratti.
    # Senza questo MSBuild/dotnet build incrementale puo' ignorare i sorgenti
    # appena patchati (Anomalia 9).
    now = datetime.now().timestamp()
    extracted_files: list[str] = []
    touched = 0
    for member in members:
        norm_member = member.replace("\\", "/")
        if norm_member.endswith("/"):
            continue
        path = eff_solution_root / norm_member
        if not path.is_file():
            fallback = eff_solution_root / member
            if fallback.is_file():
                path = fallback
        if path.is_file():
            os.utime(path, times=(now, now))
            extracted_files.append(norm_member)
            touched += 1
    _log(f"==> Timestamp aggiornati su {touched} file estratti (T4.1).")

    # ZIP resta in history come copia autorevole (T1.1) — non viene eliminato.

    # T2.1 + T2.2 + T2.3: esegui solo lo script dichiarato; elimina in finally.
    if declared_script_rel is None:
        _log("==> Nessuno script operativo dichiarato dallo ZIP. Fine.")
        return ZipProcessResult(
            ok=True,
            returncode=0,
            zip_path=src_zip,
            archived_zip=archived_zip,
            members=members,
            extracted_files=extracted_files,
            declared_script=None,
            script_executed=False,
            script_removed=False,
            touched_count=touched,
            output_lines=[],
        )

    script_path = (eff_solution_root / declared_script_rel).resolve()
    try:
        script_path.relative_to(eff_solution_root)
    except ValueError:
        err = f"Script dichiarato risolve fuori dalla solution root: {declared_script_rel}"
        _log(f"ERRORE: {err}")
        return ZipProcessResult(
            ok=False,
            returncode=1,
            zip_path=src_zip,
            archived_zip=archived_zip,
            members=members,
            extracted_files=extracted_files,
            declared_script=declared_script_rel,
            touched_count=touched,
            error=err,
        )

    if not script_path.is_file():
        err = f"Script dichiarato dallo ZIP non trovato dopo estrazione: {declared_script_rel}"
        _log(f"ERRORE: {err}")
        return ZipProcessResult(
            ok=False,
            returncode=1,
            zip_path=src_zip,
            archived_zip=archived_zip,
            members=members,
            extracted_files=extracted_files,
            declared_script=declared_script_rel,
            touched_count=touched,
            error=err,
        )

    _log(f"==> Script dichiarato dallo ZIP: {declared_script_rel}")
    captured_output: list[str] = []
    script_removed = False
    rc = 1
    try:
        rc = invoke_llm_script(
            script_path,
            eff_solution_root,
            log_file=log_file,
            write_tolllm_log=write_tolllm_log,
            on_log=on_log,
            output_lines=captured_output,
        )
        if rc != 0:
            _log(f"==> {script_path.name} terminato con exit code {rc}.")
    finally:
        # T2.3: elimina lo script estratto; la copia autorevole resta nel ZIP in history
        try:
            if script_path.is_file():
                script_path.unlink()
                script_removed = True
                _log(f"==> Script estratto eliminato (T2.3): {declared_script_rel}")
        except OSError as exc:
            _log(f"==> WARNING: impossibile eliminare script estratto {declared_script_rel}: {exc}")

    return ZipProcessResult(
        ok=(rc == 0),
        returncode=rc,
        zip_path=src_zip,
        archived_zip=archived_zip,
        members=members,
        extracted_files=extracted_files,
        declared_script=declared_script_rel,
        script_executed=True,
        script_removed=script_removed,
        touched_count=touched,
        output_lines=captured_output,
        error=(None if rc == 0 else f"Script terminato con exit code {rc}."),
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Processa ZIP o script FromLlm-*.{py|ps1} da Downloads o da path esplicito."
    )
    parser.add_argument(
        "--zip",
        dest="zip_path",
        type=Path,
        default=None,
        help="Path esplicito dello ZIP da processare (bypassa scansione Downloads).",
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
    write_tolllm_log = not args.no_tolllm_log
    log_file: Path | None = args.log_file
    log_target = _resolve_log_target(log_file, write_tolllm_log)

    def _log(msg: str) -> None:
        log(msg, log_file=log_file, write_tolllm_log=write_tolllm_log)

    orchestrated = os.environ.get("TURBOAI_ORCHESTRATED") == "1"
    if not orchestrated and log_target is not None:
        log_target.parent.mkdir(parents=True, exist_ok=True)
        log_target.write_text("", encoding="utf-8", newline="\n")
    _log("=== process-zip-and-scripts-from-llm v1.10 (Python) ===")
    _log(f"Esecuzione avviata: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    _log(f"Solution Root: {SOLUTION_ROOT}")

    if args.zip_path is not None:
        result = process_zip_file(
            args.zip_path,
            solution_root=SOLUTION_ROOT,
            history_dir=HISTORY_DIR,
            log_file=log_file,
            write_tolllm_log=write_tolllm_log,
        )
        if not orchestrated and result.script_executed:
            _log("==> Esecuzione completata.")
        return result.returncode

    _log(f"==> Cerco in Download il file piu' recente con pattern '{ZIP_PATTERN}'...")
    zip_candidates = list(DOWNLOADS_PATH.glob(ZIP_PATTERN))
    latest_zip = latest_by_mtime(zip_candidates)

    if latest_zip is None:
        # T2.4: ramo standalone esplicito — solo script da Downloads, niente scan root/temp
        _log("==> Nessuno zip trovato. Cerco in Download lo script standalone piu' recente (.ps1 o .py)...")
        script_candidates = [
            p for pattern in SCRIPT_PATTERNS for p in DOWNLOADS_PATH.glob(pattern)
        ]
        latest_script = latest_by_mtime(script_candidates)

        if latest_script is None:
            err = f"Nessuno zip o script FromLlm-*.{{py|ps1}} trovato in {DOWNLOADS_PATH}."
            _log(f"ERRORE: {err}")
            return 1

        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        dest_script = TEMP_DIR / latest_script.name
        _log(f"==> Script standalone selezionato: {latest_script.name}")
        _log("==> Stage in .turbo-ai/temp (T2.4)...")
        if dest_script.exists():
            dest_script.unlink()
        shutil.move(str(latest_script), str(dest_script))

        rc = 1
        try:
            rc = invoke_llm_script(
                dest_script,
                SOLUTION_ROOT,
                log_file=log_file,
                write_tolllm_log=write_tolllm_log,
            )
            if rc != 0:
                _log(f"==> Script terminato con exit code {rc}.")
        finally:
            # T2.4: elimina in finally (allineato al ramo ZIP)
            try:
                if dest_script.is_file():
                    dest_script.unlink()
                    _log(f"==> Script standalone eliminato (T2.4): {dest_script.name}")
            except OSError as exc:
                _log(f"==> WARNING: impossibile eliminare script standalone {dest_script.name}: {exc}")

        if not orchestrated:
            _log("==> Esecuzione completata.")
        return rc

    # --- Gestione ZIP (T1.1 + T1.2 + T2.1..T2.3 + T4.1) ---
    result = process_zip_file(
        latest_zip,
        solution_root=SOLUTION_ROOT,
        history_dir=HISTORY_DIR,
        log_file=log_file,
        write_tolllm_log=write_tolllm_log,
    )
    if not orchestrated and result.script_executed:
        _log("==> Esecuzione completata.")
    return result.returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        try:
            parsed, _ = build_arg_parser().parse_known_args(sys.argv[1:])
            log(
                f"ERRORE: {exc}",
                log_file=parsed.log_file,
                write_tolllm_log=not parsed.no_tolllm_log,
            )
        except BaseException:
            print(f"ERRORE: {exc}", file=sys.stderr)
        sys.exit(1)
