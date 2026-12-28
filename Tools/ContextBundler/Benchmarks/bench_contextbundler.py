#!/usr/bin/env python3
"""Benchmark riproducibile di ContextBundler (solo stdlib).

Uso: python bench_contextbundler.py <exe> [--runs 30] [--passes 2]
     [--report FILE.md] [--outputs DIR] [--reference DIR]
--outputs salva i bundle prodotti; --reference li confronta con quelli salvati.
Exit code: 0 ok, 1 errore o output diversi.
"""
import argparse, base64, ctypes, math, os, platform, random, shutil, statistics
import stat, subprocess, sys, tempfile, time
from pathlib import Path

SEED = 20261228
# Percorso fisso: la root compare nell'header del bundle e deve essere stabile.
WORK = Path(tempfile.gettempdir()) / "contextbundler-bench"
CASES = ["floor", "small", "medium", "medium-git", "large"]
SIZES = {"floor": (1, 0), "small": (10, 10), "medium": (50, 20),
         "medium-git": (50, 20), "large": (1000, 16)}
WORDS = ("perché così città già più però lunedì valore riga modulo servizio "
         "lettura scrittura indice elenco calcolo risultato").split()


def content(rng, ext, size):
    if size == 0:
        return "x\n"
    lines, total, i = [], 0, 0
    while total < size:
        text = " ".join(rng.choice(WORDS) for _ in range(9))
        line = f'  "k{i}": "{text}",' if ext == ".json" else f"// {i} {text}"
        lines.append(line)
        total += len(line.encode("utf-8")) + 1
        i += 1
    if ext == ".json":
        lines = ["{", *lines, '  "end": true', "}"]
    return "\n".join(lines) + "\n"


def rmtree(path):
    def writable(func, p, _):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if path.exists():
        shutil.rmtree(path, onerror=writable)


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8")


def make_dataset(case):
    count, kb = SIZES[case]
    root = WORK / case / "root"
    root.mkdir(parents=True)
    rng = random.Random(f"{SEED}-{case.removesuffix('-git')}")
    entries = []
    for n in range(count):
        ext = (".cs", ".json", ".md", ".txt")[n % 4]
        rel = f"src/d{n % 10}/file{n:04d}{ext}"
        data = content(rng, ext, kb * 1024)
        if n % 2 == 1:
            data = data.replace("\n", "\r\n")
        raw = data.encode("utf-8")
        if n == 2:
            raw = b"\xef\xbb\xbf" + raw
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(raw)
        entries.append(f"{rel}:2-20,30-40" if n % 10 == 4 else rel)
    request = WORK / case / "context-request-bench.md"
    request.write_bytes(("# bench\n" + "\n".join(entries) + "\n").encode("utf-8"))
    if case.endswith("-git"):
        ident = ["-c", "user.name=bench", "-c", "user.email=bench@localhost",
                 "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]
        for cmd in (["init", "-q"], [*ident, "add", "-A"],
                    [*ident, "commit", "-q", "--no-verify", "-m", "dataset"]):
            r = git(root, *cmd)
            if r.returncode:
                raise RuntimeError(f"git {cmd}: {r.stderr}")
    elif git(root, "rev-parse", "--is-inside-work-tree").returncode == 0:
        raise RuntimeError(f"{root} è dentro un repository Git: cambia TEMP")
    return root, request


class MemCounters(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [
        (n, ctypes.c_size_t) for n in
        ("peak_ws", "ws", "qpp", "qp", "qpnp", "qnp", "pf", "peak_pf")]


def peak_memory(proc):
    """Picco working set del solo exe (esclusi i figli git). Solo Windows."""
    if os.name != "nt":
        return None
    from ctypes import wintypes
    fn = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    fn.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    fn.restype = wintypes.BOOL
    c = MemCounters()
    c.cb = ctypes.sizeof(c)
    ok = fn(int(proc._handle), ctypes.byref(c), c.cb)
    return c.peak_ws if ok else None


def run_once(exe, root, request, out, b64, env):
    cmd = [str(exe), str(root), str(request), str(out)] + (["--base64"] if b64 else [])
    start = time.perf_counter()
    proc = subprocess.Popen(cmd, cwd=out.parent, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = proc.communicate()
    elapsed = (time.perf_counter() - start) * 1000
    if proc.returncode:
        raise RuntimeError(f"exit {proc.returncode}: {' '.join(cmd)}\n"
                           f"{err.decode('utf-8', 'replace')}")
    return elapsed, peak_memory(proc)


def normalize(path, b64):
    data = path.read_bytes()
    if b64:
        data = base64.b64decode(data.strip(), validate=True)
    kept, header, in_git = [], True, False
    for line in data.splitlines(keepends=True):
        if header:
            if line.startswith(b"<<<FILE "):
                header = False
            elif line.startswith((b"# Generated:", b"# ContextBundler V")):
                continue
            elif line.startswith(b"# git log -1"):
                in_git = True
                continue
            elif in_git and line.startswith(b"#"):
                continue
            else:
                in_git = False
        kept.append(line)
    return b"".join(kept)


def cpu_name():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except (ImportError, OSError):
        return platform.processor() or "n/d"


def ram_gb():
    if os.name != "nt":
        return "n/d"

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (n, ctypes.c_uint64) for n in ("total", "b", "c", "d", "e", "f", "g")]
    s = Status()
    s.length = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return f"{s.total / 2**30:.1f} GB"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exe", type=Path)
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--passes", type=int, default=2)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--outputs", type=Path)
    ap.add_argument("--reference", type=Path)
    a = ap.parse_args()
    exe = a.exe.resolve()
    if not exe.is_file() or a.runs < 15 or a.passes < 1:
        ap.error("exe inesistente, --runs < 15 o --passes < 1")

    env = dict(os.environ)
    env.pop("TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64", None)
    rmtree(WORK)
    datasets = {c: make_dataset(c) for c in CASES}
    results, first, diffs = {}, {}, []
    for p in range(a.passes):
        for case, (root, request) in datasets.items():
            for b64 in (False, True):
                key = f"{case}{'-b64' if b64 else ''}"
                out = WORK / case / f"{key}.out"
                run_once(exe, root, request, out, b64, env)  # warmup scartato
                samples = [run_once(exe, root, request, out, b64, env)
                           for _ in range(a.runs)]
                times = sorted(t for t, _ in samples)
                mems = [m for _, m in samples if m]
                results.setdefault(key, []).append(
                    (statistics.median(times),
                     times[math.ceil(0.95 * len(times)) - 1],
                     max(mems) if mems else None))
                norm = normalize(out, b64)
                if first.setdefault(key, norm) != norm:
                    diffs.append(f"{key}: passata {p + 1} diversa dalla 1")
                print(f"passata {p + 1} {key}: mediana {results[key][-1][0]:.1f} ms",
                      flush=True)

    for key, data in first.items():
        if a.reference:
            ref = a.reference / f"{key}.norm"
            if not ref.is_file() or ref.read_bytes() != data:
                diffs.append(f"{key}: diverso dal riferimento")
        if a.outputs:
            a.outputs.mkdir(parents=True, exist_ok=True)
            (a.outputs / f"{key}.norm").write_bytes(data)

    dotnet = subprocess.run(["dotnet", "--version"], capture_output=True,
                            text=True).stdout.strip() if shutil.which("dotnet") else "n/d"
    md = [
        "# ContextBundler - Baseline benchmark", "",
        f"- Data: {time.strftime('%Y-%m-%d %H:%M')}",
        f"- Macchina: {cpu_name()}; {os.cpu_count()} thread; RAM {ram_gb()}",
        f"- OS: {platform.platform()}; SDK: {dotnet}; Python {platform.python_version()}",
        f"- Exe: {exe.stat().st_size} byte",
        f"- Run per caso: {a.runs} + 1 warmup; passate: {a.passes}; seed {SEED}",
        "- Invocazione: `python Tools/ContextBundler/Benchmarks/bench_contextbundler.py "
        "<exe> [--runs N] [--passes N] [--report F] [--outputs DIR] [--reference DIR]`",
        "- I casi non git pagano comunque il tentativo fallito di chiamare git.",
        "- Picco memoria: working set del solo exe, figli git esclusi"
        + ("." if os.name == "nt" else " (non misurato)."), "",
        "| Caso | " + " | ".join(f"Mediana P{i+1} ms | p95 P{i+1} ms" for i in range(a.passes))
        + " | Scarto mediane | Picco MiB |",
        "|---|" + "---:|" * (2 * a.passes + 2),
    ]
    noisy = []
    for key, rows in results.items():
        medians = [r[0] for r in rows]
        spread = (max(medians) - min(medians)) / min(medians) * 100
        if spread > 10:
            noisy.append(key)
        mems = [r[2] for r in rows if r[2]]
        mem = f"{max(mems) / 2**20:.1f}" if mems else "n/m"
        cells = " | ".join(f"{m:.1f} | {p95:.1f}" for m, p95, _ in rows)
        md.append(f"| {key} | {cells} | {spread:.1f}% | {mem} |")
    md += ["", "- Rumore oltre il 10%: " + (", ".join(noisy) or "nessuno"),
           "- Confronto output: " + ("; ".join(diffs) or "identici")]
    text = "\n".join(md) + "\n"
    if a.report:
        a.report.write_bytes(text.encode("utf-8"))
    print(text)
    rmtree(WORK)
    return 1 if diffs else 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.exit(main())
