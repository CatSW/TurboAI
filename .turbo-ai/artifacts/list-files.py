#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 3.0
# Last modified: 2026-12-01

"""Genera ls.txt (nella cartella Download) con l'elenco dei file rilevanti della repository.

Supporta sia solution .NET/C# sia solution/progetti web (html, js, css, mjs, png, webp, ...).
Uso: list-files.py [target]   (senza argomenti mostra il menu interattivo)
"""

import fnmatch
import os
import sys
from datetime import datetime

# --------------------------------------------------------------------------- #
# Configurazione
# --------------------------------------------------------------------------- #

# Estensioni incluse nell'elenco (per le modalita' diverse da 'Tools')
DOTNET_EXTENSIONS = {
    '.slnx', '.sln', '.csproj', '.csprj', '.cs',
}
COMMON_EXTENSIONS = {
    '.json', '.xml', '.md', '.py', '.ps1', '.cmd', '.yml', '.yaml',
}
WEB_EXTENSIONS = {
    '.html', '.js', '.mjs', '.css', '.png', '.webp',
}
ALLOWED_EXTENSIONS = DOTNET_EXTENSIONS | COMMON_EXTENSIONS | WEB_EXTENSIONS

# Cartelle escluse (nome singolo, confronto case-insensitive, supporta wildcard glob)
EXCLUDE_DIRS = [
    'bin', 'obj', 'packages', 'TestResults', 'node_modules', 'artifacts',
    '.ai-context', '.turbo-ai', '.git', '.vs', 'old.*',
]

# File esclusi per nome (glob, case-insensitive): bundle/librerie minificate
EXCLUDE_FILES = ['*.min.js', '*.min.mjs', '*.min.css']

# Estensioni usate per l'auto-discovery dei progetti (voci di menu)
PROJECT_MARKERS = {'.csproj', '.slnx'}


# --------------------------------------------------------------------------- #
# Utilita' console
# --------------------------------------------------------------------------- #

_COLORS = {'cyan': '36', 'darkgray': '90', 'green': '32', 'red': '31'}


def _enable_ansi():
    if os.name == 'nt':
        os.system('')  # abilita le sequenze VT nella console di Windows


def cprint(text='', color=None):
    if color and sys.stdout.isatty():
        print('\033[{}m{}\033[0m'.format(_COLORS[color], text))
    else:
        print(text)


def clear_screen():
    if sys.stdout.isatty():
        os.system('cls' if os.name == 'nt' else 'clear')


# --------------------------------------------------------------------------- #
# Percorsi
# --------------------------------------------------------------------------- #

def get_downloads_dir():
    """Cartella Download dell'utente (Known Folder su Windows, ~/Downloads altrove)."""
    if os.name == 'nt':
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [('Data1', wintypes.DWORD),
                            ('Data2', wintypes.WORD),
                            ('Data3', wintypes.WORD),
                            ('Data4', ctypes.c_ubyte * 8)]

            # FOLDERID_Downloads = {374DE290-123F-4565-9164-39C4925E467B}
            folder_id = GUID(0x374DE290, 0x123F, 0x4565,
                             (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B))
            path_ptr = ctypes.c_void_p()
            shell32 = ctypes.windll.shell32
            ole32 = ctypes.windll.ole32
            shell32.SHGetKnownFolderPath.argtypes = [
                ctypes.POINTER(GUID), wintypes.DWORD, wintypes.HANDLE,
                ctypes.POINTER(ctypes.c_void_p)]
            ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]

            if shell32.SHGetKnownFolderPath(ctypes.byref(folder_id), 0, None,
                                            ctypes.byref(path_ptr)) == 0:
                try:
                    return ctypes.wstring_at(path_ptr.value)
                finally:
                    ole32.CoTaskMemFree(path_ptr)
        except Exception:
            pass  # fallback sotto

    fallback = os.path.join(os.path.expanduser('~'), 'Downloads')
    if os.path.isdir(fallback):
        return fallback
    raise RuntimeError("Impossibile individuare la cartella Download dell'utente corrente.")


def is_inside(path, root):
    path = os.path.normcase(os.path.abspath(path))
    root = os.path.normcase(os.path.abspath(root))
    return path == root or path.startswith(root + os.sep)


# --------------------------------------------------------------------------- #
# Scansione file
# --------------------------------------------------------------------------- #

def _match_any(name, patterns):
    name = name.casefold()
    return any(fnmatch.fnmatchcase(name, p.casefold()) for p in patterns)


def walk_files(base):
    """Visita ricorsivamente 'base' potando le cartelle escluse (niente discesa in node_modules ecc.)."""
    for dirpath, dirnames, filenames in os.walk(base, onerror=lambda e: None):
        dirnames[:] = sorted(d for d in dirnames if not _match_any(d, EXCLUDE_DIRS))
        for name in sorted(filenames):
            yield os.path.join(dirpath, name)


def collect_standard_files(base):
    result = []
    for path in walk_files(base):
        name = os.path.basename(path)
        ext = os.path.splitext(name)[1].lower()
        if ext in ALLOWED_EXTENSIONS and not _match_any(name, EXCLUDE_FILES):
            result.append(path)
    return result


def collect_tools_files(tools_dir, script_dir):
    result = []
    for name in sorted(os.listdir(tools_dir)):
        full = os.path.join(tools_dir, name)
        if os.path.isfile(full) and name.lower().endswith('.cmd'):
            result.append(full)
    for name in sorted(os.listdir(script_dir)):
        full = os.path.join(script_dir, name)
        if os.path.isfile(full) and os.path.splitext(name)[1].lower() in ('.py', '.ps1'):
            result.append(full)
    return result


def discover_project_dirs(solution_root):
    found = []
    for path in walk_files_all(solution_root):
        if os.path.splitext(path)[1].lower() in PROJECT_MARKERS:
            d = os.path.dirname(path)
            if d not in found:
                found.append(d)
    return found


def walk_files_all(base):
    # Come walk_files, ma senza filtro sulle estensioni (serve per l'auto-discovery)
    return walk_files(base)


# --------------------------------------------------------------------------- #
# Selezione target
# --------------------------------------------------------------------------- #

def build_modes(solution_root, script_dir):
    modes = {}
    modes['1'] = {'name': 'Solution (Intera Repository)', 'dir': solution_root, 'type': 'Standard'}
    idx = 2

    tools_dir = os.path.abspath(os.path.join(script_dir, '..'))
    if os.path.isdir(tools_dir):
        modes[str(idx)] = {'name': 'TurboAi-Tools', 'dir': tools_dir, 'type': 'Tools'}
        idx += 1

    for d in discover_project_dirs(solution_root):
        rel = os.path.relpath(d, solution_root)
        if rel != '.':
            modes[str(idx)] = {'name': rel, 'dir': d, 'type': 'Project'}
            idx += 1
    return modes


def select_mode(modes, target, solution_root):
    if not target.strip():
        cprint('===================================', 'cyan')
        cprint('  List Files - Selezione Modalita', 'cyan')
        cprint('===================================', 'cyan')
        for key, mode in modes.items():
            print('  {}) {}'.format(key, mode['name']))
        cprint('===================================', 'cyan')
        print()
        choice = input("Seleziona un'opzione [1-{}]: ".format(len(modes))).strip()
        if choice not in modes:
            raise ValueError("Opzione non valida: '{}'.".format(choice))
        return modes[choice]

    t = target.casefold()
    for mode in modes.values():
        if mode['name'].casefold() == t:
            return mode
    for mode in modes.values():
        if t in mode['name'].casefold():
            return mode

    resolved = os.path.abspath(os.path.join(solution_root, target))
    if os.path.exists(resolved) and is_inside(resolved, solution_root):
        return {'name': target, 'dir': resolved, 'type': 'CustomPath'}
    raise ValueError("Target '{}' non riconosciuto e percorso non esistente.".format(target))


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #

def format_lines(paths, solution_root):
    entries = []
    for p in paths:
        try:
            st = os.stat(p)
        except OSError:
            continue  # file sparito o link rotto
        entries.append((st.st_mtime, st.st_size, p))
    entries.sort(key=lambda e: e[0], reverse=True)

    lines = []
    for mtime, size, p in entries:
        rel = os.path.relpath(p, solution_root)
        kb = '{:.1f}'.format(round(size / 1024, 1)).replace('.', ',')  # formato it-IT
        date = datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M:%S')
        lines.append('{}  {} ({} KB)'.format(date, rel, kb))
    return lines


def main():
    _enable_ansi()
    clear_screen()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    solution_root = os.path.abspath(os.path.join(script_dir, '..', '..'))

    if not os.path.exists(os.path.join(solution_root, '.git')):
        raise RuntimeError(
            'La directory individuata non sembra essere la root del repository Git: ' + solution_root)

    modes = build_modes(solution_root, script_dir)
    selected = select_mode(modes, ' '.join(sys.argv[1:]), solution_root)

    if selected['type'] == 'Tools':
        files = collect_tools_files(selected['dir'], script_dir)
    else:
        files = collect_standard_files(selected['dir'])

    output_file = os.path.join(get_downloads_dir(), 'ls.txt')
    lines = ['Solution root: ' + solution_root,
             'Target selezionato: ' + selected['name'],
             '']
    lines += format_lines(files, solution_root)

    with open(output_file, 'w', encoding='utf-8', newline='') as f:
        f.write('\r\n'.join(lines) + '\r\n')

    print()
    cprint('Modalita: ' + selected['name'], 'cyan')
    cprint('Root della solution: ' + solution_root, 'darkgray')
    cprint('Elenco generato in: ' + output_file, 'green')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:
        print()
        cprint("ERRORE durante la generazione dell'elenco:", 'red')
        cprint(str(exc), 'red')
        print()
        try:
            input('Premere INVIO per chiudere')
        except EOFError:
            pass
        sys.exit(1)
