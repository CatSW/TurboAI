#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.5.1

import codecs
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

# Configurazione UTF-8 e ANSI su Windows
if sys.platform == "win32":
    os.system("chcp 65001 >nul")
    os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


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

CLR_GREEN = "\033[92m"
CLR_YELLOW = "\033[93m"
CLR_RED = "\033[91m"
CLR_CYAN = "\033[96m"
CLR_BOLD_GREEN = "\033[1;92m"
CLR_BOLD_YELLOW = "\033[1;93m"
CLR_BOLD_RED = "\033[1;91m"
CLR_BOLD_CYAN = "\033[1;96m"
CLR_RESET = "\033[0m"

BANNER = f"{CLR_GREEN}=================== [ NEW LOG DETECTED ] ==================={CLR_RESET}"
HEADER_FINGERPRINT_BYTES = 512

SCRIPT_DIR = Path(__file__).resolve().parent
CATSW_DIR = SCRIPT_DIR.parent
WIN_POS_CONFIG = CATSW_DIR / "tail-watch.json"
GET_WIN_POS_SCRIPT = SCRIPT_DIR / "get-win-pos.ps1"

_WT_POS_RE = re.compile(r'set "WT_POS=(-?\d+),(-?\d+)"')
_WT_SIZE_RE = re.compile(r'set "WT_SIZE=(\d+),(\d+)"')

_CRITICAL_ERROR_RE = re.compile(
    r"(?:\bRISULTATO\s*:\s*(?:FAIL|ERROR)\b"
    r"|^\s*\[TAI-DIAG\]\s+ERROR\b"
    r"|^\s*\[TAI-OUTCOME\].*\bstatus=(?:ERROR|REFUSED|INVALID|FAIL)\b"
    r"|^\s*CHECK-COMMIT:\s*FAIL\b)"
)
_ERROR_RE = re.compile(
    r"(?:^\s*(?:ERRORE|ERROR|FAIL|FAILED)\b(?:\s*[:!]|$|\s*\()"
    r"|^\s*\[(?:ERROR|FAIL)\]"
    r"|^\s*[-*]\s*\[ERROR\b"
    r"|^\s*(?:Traceback \(most recent call last\):|(?:Assertion|Runtime|Syntax|Value|Type|Key|Attribute|OSError|FileNotFound)\w*(?:Error|Exception):))"
)
_CRITICAL_WARNING_RE = re.compile(
    r"(?:^\s*\[TAI-DIAG\]\s+WARNING\b"
    r"|^\s*\[TAI-OUTCOME\].*\bstatus=WARNING\b)"
)
_WARNING_RE = re.compile(
    r"(?:^\s*(?:WARNING|ATTENZIONE|WARN)\b(?:\s*[:!]|$)"
    r"|^\s*\[(?:WARNING|WARN)\]"
    r"|^\s*[-*]\s*\[WARNING\b"
    r"|\bRISULTATO\s*:\s*WARNING\b"
    r"|^\s*\[TAI-DIAG\]\s+ACTION:)"
)
_HEADER_RE = re.compile(
    r"(?:^\s*PROSSIMO PASSO\s*:"
    r"|^\s*={3,}.*={3,}\s*$"
    r"|^\s*---\s+.*\s+---\s*$)"
)
_COMMAND_RE = re.compile(r"^\s*(?:\.\\tais\b|tais(?:\.cmd)?\b|git\b)")
_CRITICAL_OK_RE = re.compile(
    r"(?:\bRISULTATO\s*:\s*OK\b"
    r"|^\s*CHECK-COMMIT:\s*PASS\b)"
)
_OK_RE = re.compile(
    r"(?:^\s*(?:OK\s*:|OK\s*$|OK\s*\(|PASS\s*:|PASS\s*$|PASSED\b|\[PASS\]|\[OK\]|Done\.?\s*$)"
    r"|^\s*\[TAI-OUTCOME\].*\bstatus=OK\b"
    r"|\b(?:PASS|PASSED)\b)"
)


def _split_line_ending(line: str) -> tuple[str, str]:
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""


def format_log_line(line: str) -> str:
    """Applica evidenziazione ANSI a una singola riga preservandone il terminatore."""
    if not line:
        return line
    body, ending = _split_line_ending(line)
    if not body.strip() or "\033[" in body:
        return line

    if _CRITICAL_ERROR_RE.search(body):
        color = CLR_BOLD_RED
    elif _ERROR_RE.search(body):
        color = CLR_RED
    elif _CRITICAL_WARNING_RE.search(body):
        color = CLR_BOLD_YELLOW
    elif _WARNING_RE.search(body):
        color = CLR_YELLOW
    elif _HEADER_RE.search(body):
        color = CLR_BOLD_CYAN
    elif _COMMAND_RE.search(body):
        color = CLR_CYAN
    elif _CRITICAL_OK_RE.search(body):
        color = CLR_BOLD_GREEN
    elif _OK_RE.search(body):
        color = CLR_GREEN
    else:
        return line

    return f"{color}{body}{CLR_RESET}{ending}"


def format_log_text(text: str) -> str:
    """Applica format_log_line a tutte le righe di un blocco di testo."""
    if not text:
        return ""
    return "".join(format_log_line(line) for line in text.splitlines(keepends=True))


class LineChunkFormatter:
    """Decodifica chunk UTF-8 incrementali e formatta solo righe complete fino a flush/timeout."""

    def __init__(self) -> None:
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._pending = ""
        self._pending_since: Optional[float] = None

    def feed(self, data: bytes, now: Optional[float] = None) -> str:
        if not data:
            return ""
        text = self._decoder.decode(data, final=False)
        if not text:
            return ""
        buf = self._pending + text
        if buf.endswith("\r"):
            self._pending = buf
            if self._pending_since is None:
                self._pending_since = now
            return ""
        last_nl = buf.rfind("\n")
        if last_nl == -1:
            self._pending = buf
            if self._pending_since is None:
                self._pending_since = now
            return ""
        complete = buf[: last_nl + 1]
        self._pending = buf[last_nl + 1 :]
        self._pending_since = now if self._pending else None
        return format_log_text(complete)

    def flush(self, final: bool = False) -> str:
        tail = self._decoder.decode(b"", final=final)
        buf = self._pending + tail
        self._pending = ""
        self._pending_since = None
        if not buf:
            return ""
        return format_log_text(buf)

    def flush_if_stale(self, now: float, grace_seconds: float = 0.7) -> str:
        if (
            self._pending
            and self._pending_since is not None
            and (now - self._pending_since) >= grace_seconds
        ):
            return self.flush(final=False)
        return ""

    def reset(self) -> str:
        out = self.flush(final=True)
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        return out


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


def read_file_direct(file_path: Path, offset: int, last_header: bytes):
    try:
        flags = os.O_RDONLY
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        fd = os.open(str(file_path), flags)
        try:
            size = os.lseek(fd, 0, os.SEEK_END)

            read_len = max(HEADER_FINGERPRINT_BYTES, len(last_header))
            os.lseek(fd, 0, os.SEEK_SET)
            current_header = os.read(fd, read_len)

            was_reset = False
            if size < offset or (offset > 0 and len(last_header) > 0 and not current_header.startswith(last_header)):
                offset = 0
                was_reset = True

            os.lseek(fd, offset, os.SEEK_SET)
            bytes_to_read = size - offset
            if bytes_to_read > 0:
                data = os.read(fd, bytes_to_read)
                return data, offset + len(data), was_reset, current_header[:HEADER_FINGERPRINT_BYTES]

            return b"", size, was_reset, current_header[:HEADER_FINGERPRINT_BYTES]
        finally:
            os.close(fd)
    except (OSError, FileNotFoundError):
        return b"", offset, False, last_header


def show_last_lines(file_path: Path, n: int = 50) -> tuple[int, bytes]:
    try:
        flags = os.O_RDONLY
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        fd = os.open(str(file_path), flags)
        try:
            size = os.lseek(fd, 0, os.SEEK_END)
            os.lseek(fd, 0, os.SEEK_SET)
            header = os.read(fd, HEADER_FINGERPRINT_BYTES)
            if size == 0:
                return 0, b""

            max_read = min(size, 256 * 1024)
            start = max(0, size - max_read)
            os.lseek(fd, start, os.SEEK_SET)
            data = os.read(fd, size - start)
            text = data.decode("utf-8", errors="replace")
            lines = text.splitlines(keepends=True)
            last = lines[-n:] if len(lines) > n else lines
            if last:
                print(format_log_text("".join(last)), end="", flush=True)
            return size, header
        finally:
            os.close(fd)
    except (OSError, FileNotFoundError):
        return 0, b""


def main():
    if len(sys.argv) < 2:
        print("Uso: tail-watch <file_path> [secondi_inattivita]")
        sys.exit(1)

    file_path = Path(sys.argv[1]).resolve()
    inactivity_limit = 15
    if len(sys.argv) > 2:
        try:
            inactivity_limit = int(sys.argv[2])
            if inactivity_limit < 1:
                inactivity_limit = 15
        except ValueError:
            sys.exit(1)

    if not file_path.exists():
        print(f"Errore: Il file '{file_path}' non esiste.")
        sys.exit(1)

    print(f"{CLR_BOLD_CYAN}=== tail-watch V1.5.1 su: {file_path.name} ==={CLR_RESET}")
    print(f"Avviso inattività: {inactivity_limit}s")
    print(f"{CLR_CYAN}💡 Per personalizzare posizione/dimensione: sposta e ridimensiona la finestra, poi premi Ctrl+C{CLR_RESET}\n")

    last_offset, last_header = show_last_lines(file_path, 50)
    last_update = time.time()
    warning_active = False
    poll_interval = 0.35
    formatter = LineChunkFormatter()

    while True:
        try:
            time.sleep(poll_interval)

            if not file_path.exists():
                continue

            now = time.time()
            data, new_offset, was_reset, current_header = read_file_direct(file_path, last_offset, last_header)

            if data or was_reset:
                if was_reset:
                    stale = formatter.reset()
                    if stale:
                        print(stale, end="", flush=True)
                if was_reset or warning_active:
                    print(f"\n{BANNER}")
                    warning_active = False

                if data:
                    formatted = formatter.feed(data, now=now)
                    if formatted:
                        print(formatted, end="", flush=True)
                last_offset = new_offset
                last_header = current_header
                last_update = now
            else:
                flushed = formatter.flush_if_stale(now)
                if flushed:
                    print(flushed, end="", flush=True)
                elapsed = int(now - last_update)
                if elapsed >= inactivity_limit and not warning_active:
                    time_str = datetime.fromtimestamp(last_update).strftime("%H:%M:%S")
                    print(
                        f"\n{CLR_YELLOW}[TailWatch] ⚠️  Nessuna modifica al file da {elapsed}s. "
                        f"(Ultimo update: {time_str}){CLR_RESET}",
                        flush=True,
                    )
                    warning_active = True

        except KeyboardInterrupt:
            update_win_pos_if_changed(WIN_POS_CONFIG, GET_WIN_POS_SCRIPT)
            print(
                f"\n{CLR_CYAN}Posizione e dimensione finestra aggiornata. "
                f"Se si vuole terminare il Watcher premere la x del bordo in alto a destra.{CLR_RESET}\n",
                flush=True,
            )
            time.sleep(1)


if __name__ == "__main__":
    main()
