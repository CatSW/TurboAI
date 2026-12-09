#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 2.0

import importlib.util
import os
import sys
from pathlib import Path
from typing import List, Optional, Tuple

# __file__ è in .turbo-ai/artifacts/switch-skill.py
_HERE = Path(__file__).resolve().parent
BASE_DIR = _HERE.parent  # .turbo-ai/
SKILLS_DIR = BASE_DIR / "skills"
# Copia transitoria per l'avvio sessione (rimossa in 2.4)
TARGET_FILE = BASE_DIR / "docs" / "skill-uso-tools.md"
CORE_NAME = "turbo-core"
NO_SELECTION = "Nessuna selezione (Seleziona un canale sotto)"


class SwitchError(Exception):
    pass


def _load(mod_name: str, file_name: str):
    mod = sys.modules.get(mod_name)
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location(mod_name, _HERE / file_name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod  # required by dataclass + annotations
    spec.loader.exec_module(mod)
    return mod


def resolver():
    return _load("resolve_skills", "resolve-skills.py")


def tai_state():
    return _load("tai_state", "tai-state.py")


def load_options(skills_dir: Optional[Path] = None) -> List[Tuple[str, Optional[str]]]:
    """Menu: voce 'nessuna selezione' + un canale per ogni sottocartella di skills/ (escluso default)."""
    options: List[Tuple[str, Optional[str]]] = [(NO_SELECTION, None)]
    rs = resolver()
    try:
        channels = rs.list_channels(skills_dir)
    except rs.ResolveError:
        channels = []
    options.extend((c, c) for c in channels)
    return options


def apply_channel(channel: str, state_path: Optional[Path] = None,
                  target_file: Optional[Path] = None,
                  skills_dir: Optional[Path] = None) -> dict:
    """Scrive `channel` nello stato (con tai-state.py set) e rigenera la copia transitoria.

    Ordine: risoluzione di turbo-core e lettura (fallisce prima di scrivere), stato, copia.
    Stato assente: creato con role plan-executor, tid / role-recover / solution-id vuoti.
    """
    rs, ts = resolver(), tai_state()
    try:
        skill_path = rs.resolve(channel, CORE_NAME, skills_dir)
    except rs.ResolveError as e:
        raise SwitchError(str(e)) from e
    try:
        content = skill_path.read_text(encoding="utf-8")
    except OSError as e:
        raise SwitchError(f"lettura di {skill_path} fallita: {e}") from e

    try:
        state = Path(state_path) if state_path else ts.default_state_path()
    except RuntimeError as e:
        raise SwitchError(str(e)) from e
    args = ["set", "--state", str(state), "--channel", channel]
    if not state.is_file():
        args += ["--role", "plan-executor", "--tid", "", "--role-recover", "", "--solution-id", ""]
    try:
        code = ts.main(args)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    if code != 0:
        raise SwitchError(f"tai-state.py set fallito (exit {code}): stato non modificato")

    target = Path(target_file) if target_file else TARGET_FILE
    try:
        target.write_text(content, encoding="utf-8")
    except OSError as e:
        raise SwitchError(f"canale scritto nello stato ma copia {target} fallita: {e}") from e
    return {"channel": channel, "skill": skill_path, "state": state, "target": target}


# Astrazione per la lettura cross-platform di un tasto in modalità raw
class KeyReader:
    def __init__(self):
        self.is_windows = os.name == 'nt'
        if not self.is_windows:
            import tty
            import termios
            self.tty = tty
            self.termios = termios

    def get_key(self):
        if self.is_windows:
            import msvcrt
            key = msvcrt.getch()
            if key in (b'\x00', b'\xe0'):
                key = msvcrt.getch()
                if key == b'H':
                    return 'UP'
                elif key == b'P':
                    return 'DOWN'
                return 'OTHER'
            elif key in (b'\r', b'\n'):
                return 'ENTER'
            return 'OTHER'
        else:
            fd = sys.stdin.fileno()
            old_settings = self.termios.tcgetattr(fd)
            try:
                self.tty.setraw(fd)
                ch = sys.stdin.read(1)
                if ch == '\x1b':  # Sequenza di escape (es. Frecce)
                    ch2 = sys.stdin.read(1)
                    if ch2 == '[':
                        ch3 = sys.stdin.read(1)
                        if ch3 == 'A':
                            return 'UP'
                        elif ch3 == 'B':
                            return 'DOWN'
                elif ch in ('\r', '\n'):
                    return 'ENTER'
                return 'OTHER'
            finally:
                self.termios.tcsetattr(fd, self.termios.TCSADRAIN, old_settings)


def render_menu(options, selected_idx):
    # Pulisce la console in modo cross-platform (Sequenza ANSI universale)
    print("\033[H\033[J", end="")
    print("=== SELEZIONE CANALE SKILL ===\n")
    print(f"Sorgente: {SKILLS_DIR}\n")
    print("Usa le frecce SU/GIÙ e premi INVIO per confermare:\n")

    for idx, (label, _) in enumerate(options):
        prefix = " [*] " if idx == selected_idx else " [ ] "
        print(f"{prefix}{label}")
    print()


def get_menu_choice(options, key_reader) -> str:
    if len(options) <= 1:
        raise FileNotFoundError(
            f"Nessun canale trovato in:\n  {SKILLS_DIR}\n"
            "Aggiungi almeno una sottocartella di canale (es. skills/B)."
        )

    selected_idx = 0
    while True:
        render_menu(options, selected_idx)
        action = key_reader.get_key()

        if action == 'UP':
            selected_idx = max(0, selected_idx - 1)
        elif action == 'DOWN':
            selected_idx = min(len(options) - 1, selected_idx + 1)
        elif action == 'ENTER':
            if selected_idx == 0:
                print("\n⚠️  Devi selezionare un canale valido! Spostati in basso con le frecce.")
                print("Premi INVIO per riprovare...")
                while key_reader.get_key() != 'ENTER':
                    pass
            else:
                return options[selected_idx][1]  # nome del canale


def main():
    key_reader = KeyReader()
    try:
        channel = get_menu_choice(load_options(), key_reader)
        res = apply_channel(channel)
        print(f"\n✅ Canale [{res['channel']}] selezionato.")
        print(f"   Stato: {res['state']}")
        print(f"   Generato 'docs/skill-uso-tools.md' da [{res['skill'].parent.name}/{res['skill'].name}].")
    except Exception as e:
        print(f"\n❌ SI È VERIFICATO UN ERRORE:\n{e}\n")
        print("Premi INVIO per chiudere...")
        while key_reader.get_key() != 'ENTER':
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
