#!/usr/bin/env python3
"""S12, one clock, in the SDK (decisions/038 in meridian-design): time comes
only from the sidecar's Now. Every other read of time in the package's own
source is a site, counted per file against tools/clock-baseline.tsv: a file
not listed may have none, and no file's count rises. Standard library only.

    python3 tools/check_one_clock.py             the check
    python3 tools/check_one_clock.py --write     lower the baseline to today's counts
    python3 tools/check_one_clock.py --self-test

A site is a reference, called or passed, to:
  wall time   time.time, time.time_ns, datetime.now, datetime.utcnow,
              datetime.today, date.today
  monotonic   time.monotonic(_ns), time.perf_counter(_ns)
  timers      time.sleep, asyncio.sleep, asyncio.wait_for, asyncio.timeout,
              asyncio.timeout_at, threading.Timer, and any .call_later or
              .call_at
Names are followed through `import x as y` and `from x import y`. Not seen:
an event loop's own .time(), whose object a reading of the source can't type.

The scope is the package's hand-written source, src/meridian, without what
is generated (`size_exempt` in tools/code-structure.toml).

Exit: 0 holds, 1 broken (each finding said), 2 asked wrongly.
"""

from __future__ import annotations

import ast
import fnmatch
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

SCOPE = "src/meridian/"
BASELINE = "tools/clock-baseline.tsv"
SITES = {
    "time.time", "time.time_ns", "time.monotonic", "time.monotonic_ns",
    "time.perf_counter", "time.perf_counter_ns", "time.sleep",
    "datetime.datetime.now", "datetime.datetime.utcnow", "datetime.datetime.today",
    "datetime.date.today",
    "asyncio.sleep", "asyncio.wait_for", "asyncio.timeout", "asyncio.timeout_at",
    "threading.Timer",
}
METHODS = {"call_later", "call_at"}


def names(tree: ast.AST) -> dict[str, str]:
    """Each local name an import binds, to the dotted name it stands for."""
    bound: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    bound[alias.asname] = alias.name
                else:
                    top = alias.name.split(".")[0]
                    bound[top] = top
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                bound[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return bound


def dotted(node: ast.AST, bound: dict[str, str]) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(bound.get(node.id, node.id))
    return ".".join(reversed(parts))


def count(text: str) -> int:
    """The time sites in one module's source."""
    tree = ast.parse(text)
    bound = names(tree)
    found = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in METHODS:
            found += 1
        elif isinstance(node, (ast.Attribute, ast.Name)) and isinstance(node.ctx, ast.Load):
            if dotted(node, bound) in SITES:
                found += 1
    return found


def counts(root: Path, exempt: list[str]) -> dict[str, int]:
    out = subprocess.run(["git", "-C", str(root), "ls-files", SCOPE], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"check-one-clock: git ls-files: {out.stderr.strip()}")
    found = {}
    for path in out.stdout.splitlines():
        if not path.endswith(".py") or any(fnmatch.fnmatch(path, g) for g in exempt):
            continue
        n = count((root / path).read_text(encoding="utf-8"))
        if n:
            found[path] = n
    return found


def read_baseline(root: Path) -> dict[str, int]:
    held = {}
    for line in (root / BASELINE).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            path, n = line.split("\t")
            held[path] = int(n)
    return held


HEADER = ("# S12: each file's count of time sites outside the sidecar's Now "
          "(tools/check_one_clock.py).\n# Lowered as each moves; never raised, and a file not "
          "listed has none (CONTRIBUTING.md, \"Code structure\").\n")


def check(root: Path, exempt: list[str]) -> list[str]:
    held = read_baseline(root)
    failures = []
    found = counts(root, exempt)
    for path, n in sorted(found.items()):
        if n > held.get(path, 0):
            failures.append(f"S12: {path} has {n} time sites, above its {held.get(path, 0)} in {BASELINE}: "
                            "time comes from the sidecar's Now")
    for path, n in sorted(held.items()):
        if found.get(path, 0) < n:
            failures.append(f"S12: {path} has {found.get(path, 0)} time sites, below its {n}: lower "
                            f"{BASELINE} (`python3 tools/check_one_clock.py --write`) with a "
                            "`Baseline-Change:` trailer")
    return failures


def write(root: Path, exempt: list[str]) -> None:
    """The baseline lowered to today's counts; never a row raised or added."""
    held = read_baseline(root) if (root / BASELINE).exists() else None
    found = counts(root, exempt)
    rows = found if held is None else {p: min(n, held[p]) for p, n in found.items() if p in held}
    (root / BASELINE).write_text(HEADER + "".join(f"{p}\t{n}\n" for p, n in sorted(rows.items())),
                                 encoding="utf-8")


def self_test() -> int:
    cases, failed = 0, []

    def expect(name: str, cond: bool) -> None:
        nonlocal cases
        cases += 1
        if not cond:
            failed.append(name)

    expect("a wall-time call is a site", count("import time\nt = time.time()\n") == 1)
    expect("an aliased import is followed", count("import datetime as dt\ndt.datetime.now()\n") == 1)
    expect("a from-import is followed", count("from time import monotonic as m\nm()\n") == 1)
    expect("a clock passed, not called, is a site", count("import time\nf(now=time.time)\n") == 1)
    expect("timers are sites",
           count("import asyncio\nasync def f(loop):\n    await asyncio.sleep(1)\n"
                 "    loop.call_later(1, g)\n") == 2)
    expect("a name that is not time's is not a site", count("def time():\n    pass\ntime()\n") == 0)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", str(root)], check=True)

        def put(path: str, text: str) -> None:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text, encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", path], check=True)

        put("src/meridian/a.py", "import time\nt = time.time()\n")
        put("src/meridian/v1/gen.py", "import time\ntime.sleep(1)\n")
        put(BASELINE, "src/meridian/a.py\t1\n")
        expect("the counts at their baseline hold", check(root, ["src/meridian/v1/*"]) == [])
        put("src/meridian/b.py", "import time\nt = time.time()\n")
        expect("a site in a file not listed fails",
               any("src/meridian/b.py has 1" in f for f in check(root, ["src/meridian/v1/*"])))
        put("src/meridian/b.py", "")
        put("src/meridian/a.py", "import time\nt = time.time()\nu = time.monotonic()\n")
        expect("a listed file's count above its row fails",
               any("above its 1" in f for f in check(root, ["src/meridian/v1/*"])))
        put("src/meridian/a.py", "")
        expect("a count below its row asks for the row lowered",
               any("below its 1" in f for f in check(root, ["src/meridian/v1/*"])))
        put("src/meridian/a.py", "import time\nt = time.time()\nu = time.monotonic()\n")
        put("src/meridian/b.py", "import time\ntime.sleep(1)\n")
        write(root, ["src/meridian/v1/*"])
        expect("--write never raises or adds a row", read_baseline(root) == {"src/meridian/a.py": 1})
    for name in failed:
        print(f"FAIL  {name}", file=sys.stderr)
    if failed:
        print(f"check-one-clock self-test FAILED: {len(failed)} of {cases}", file=sys.stderr)
        return 1
    print(f"check-one-clock self-test OK: {cases} cases, a second source of time would be caught")
    return 0


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if argv not in ([], ["--write"]):
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    cfg = tomllib.loads((root / "tools" / "code-structure.toml").read_text(encoding="utf-8"))
    exempt = cfg.get("size_exempt", [])
    if argv == ["--write"]:
        write(root, exempt)
        print(f"check-one-clock: {BASELINE} written")
        return 0
    found = check(root, exempt)
    for finding in found:
        print(finding, file=sys.stderr)
    if found:
        print(f"check-one-clock FAILED: {len(found)} finding(s)", file=sys.stderr)
        return 1
    total = sum(read_baseline(root).values())
    print(f"check-one-clock OK: {total} time sites in {len(read_baseline(root))} files, none new")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
