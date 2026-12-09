#!/usr/bin/env python3
"""S1 in the SDK, layering (decisions/038 in meridian-design): the meridian
package's modules import along the layers tools/import-layers.toml lists, and
from outside the standard library only what it allows them. Standard library
only.

    python3 tools/check_layers.py              the check
    python3 tools/check_layers.py --self-test

- A module is in the layer whose glob names it most closely (the longest
  glob that matches); a module in no layer fails.
- It imports meridian modules of its own layer or a lower one only.
- A package from outside the standard library, or one of the standard
  library's network modules (NETWORK), is imported only where `allowed`
  names it, for the module's layer or for the module itself. A `forbidden`
  package fails with its reason.

Not seen: a protocol written by hand over an allowed import; that stays with
review (decisions/038, "What the checks don't see").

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

TABLE = "tools/import-layers.toml"
SCOPE = "src/meridian/"
NETWORK = {"socket", "ssl", "http", "urllib", "socketserver", "ftplib", "smtplib", "poplib",
           "imaplib", "telnetlib", "xmlrpc"}


def module_of(path: str) -> str:
    """`src/meridian/roles/__init__.py` -> `meridian.roles`."""
    dotted = path.removeprefix("src/").removesuffix(".py").replace("/", ".")
    return dotted.removesuffix(".__init__")


def imports(path: str, text: str, known: set[str]) -> list[tuple[int, str, bool]]:
    """Each import in a module's source, as (line, the module imported,
    whether it is meridian's), relative imports made absolute and a meridian
    name taken back to the module that holds it."""
    here = module_of(path)
    package = here if path.endswith("__init__.py") else here.rsplit(".", 1)[0]
    found = []
    for node in ast.walk(ast.parse(text)):
        targets: list[str] = []
        if isinstance(node, ast.Import):
            targets = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".")
                base = ".".join(parts[: len(parts) - (node.level - 1)])
                stem = f"{base}.{node.module}" if node.module else base
            else:
                stem = node.module or ""
            targets = [f"{stem}.{alias.name}" for alias in node.names] if stem.startswith("meridian") \
                else [stem]
        for target in targets:
            if target.split(".")[0] != "meridian":
                found.append((node.lineno, target, False))
                continue
            while target not in known and "." in target:
                target = target.rsplit(".", 1)[0]
            if target in known and target != here:
                found.append((node.lineno, target, True))
    return found


def outside(name: str) -> bool:
    """Whether an import is policed: from outside the standard library, or one
    of its network modules."""
    top = name.split(".")[0]
    return top in NETWORK or (top not in sys.stdlib_module_names and top != "__future__")


def layer_of(path: str, layers: list[dict]) -> int | None:
    best: tuple[int, int] | None = None
    for i, layer in enumerate(layers):
        for glob in layer["modules"]:
            if fnmatch.fnmatch(path, glob) and (best is None or len(glob) > best[0]):
                best = (len(glob), i)
    return None if best is None else best[1]


def check(root: Path, files: list[str]) -> list[str]:
    table = tomllib.loads((root / TABLE).read_text(encoding="utf-8"))
    layers = table["layers"]
    names = [layer["name"] for layer in layers]
    allowed = table.get("allowed", {})
    forbidden = table.get("forbidden", {})
    paths = {module_of(p): p for p in files}
    failures = []
    for path in files:
        mine = layer_of(path, layers)
        if mine is None:
            failures.append(f"S1: {path} is in no layer of {TABLE}: place it")
            continue
        may = set(allowed.get(names[mine], []))
        for key, listed in allowed.items():
            if key not in names and fnmatch.fnmatch(path, key):
                may |= set(listed)
        for line, target, ours in imports(path, (root / path).read_text(encoding="utf-8"), set(paths)):
            if ours:
                theirs = layer_of(paths[target], layers)
                if theirs is not None and theirs > mine:
                    failures.append(f"S1: {path}:{line} imports {target}, of the layer {names[theirs]}, "
                                    f"from the lower layer {names[mine]}")
                continue
            if not outside(target):
                continue
            ban = next((p for p in forbidden if target == p or target.startswith(p + ".")), None)
            if ban:
                failures.append(f"S1: {path}:{line} imports {target}: {forbidden[ban]}")
            elif not any(target == p or target.startswith(p + ".") for p in may):
                failures.append(f"S1: {path}:{line} imports {target}, which {TABLE} does not allow "
                                f"in {names[mine]} or this module: allow it there, with a "
                                "`Baseline-Change:` trailer, or leave it to a plugin")
    return failures


def source(root: Path) -> list[str]:
    out = subprocess.run(["git", "-C", str(root), "ls-files", SCOPE], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"check-layers: git ls-files: {out.stderr.strip()}")
    return [p for p in out.stdout.splitlines() if p.endswith(".py")]


def self_test() -> int:
    cases, failed = 0, []

    def expect(name: str, cond: bool) -> None:
        nonlocal cases
        cases += 1
        if not cond:
            failed.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def put(path: str, text: str) -> None:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text, encoding="utf-8")

        put(TABLE, '[[layers]]\nname = "low"\nmodules = ["src/meridian/low.py"]\n'
                   '[[layers]]\nname = "high"\nmodules = ["src/meridian/*"]\n'
                   '[allowed]\nlow = []\nhigh = ["grpc"]\n"src/meridian/net.py" = ["urllib"]\n'
                   '[forbidden]\nquickfix = "FIX is the plugin\'s (R8)"\n')
        put("src/meridian/__init__.py", "")
        put("src/meridian/low.py", "import json\n")
        put("src/meridian/high.py", "import grpc\nfrom . import low\n")
        put("src/meridian/net.py", "from urllib.request import urlopen\n")
        files = ["src/meridian/__init__.py", "src/meridian/low.py", "src/meridian/high.py",
                 "src/meridian/net.py"]
        expect("the table's layers and allowances hold", check(root, files) == [])
        put("src/meridian/low.py", "from .high import x\n")
        expect("an import upward across layers fails",
               any("imports meridian.high, of the layer high" in f for f in check(root, files)))
        put("src/meridian/low.py", "import grpc\n")
        expect("a package the layer isn't allowed fails",
               any("low.py:1 imports grpc" in f for f in check(root, files)))
        put("src/meridian/low.py", "import json\n")
        put("src/meridian/high.py", "import socket\n")
        expect("a network module outside the modules allowed it fails",
               any("high.py:1 imports socket" in f for f in check(root, files)))
        put("src/meridian/high.py", "from urllib import parse\n")
        expect("a module's allowance is that module's alone",
               any("high.py:1 imports urllib" in f for f in check(root, files)))
        put("src/meridian/high.py", "import quickfix as qf\n")
        expect("a forbidden import fails with its reason",
               any("imports quickfix: FIX is the plugin's (R8)" in f for f in check(root, files)))
        put("src/meridian/high.py", "def f():\n    import yaml\n")
        expect("an import inside a function is still an import",
               any("imports yaml" in f for f in check(root, files)))
        put("src/meridian/high.py", "")
        put(TABLE, (root / TABLE).read_text().replace('modules = ["src/meridian/*"]',
                                                       'modules = ["src/meridian/high.py"]'))
        expect("a module in no layer fails", any("net.py is in no layer" in f for f in check(root, files)))
    for name in failed:
        print(f"FAIL  {name}", file=sys.stderr)
    if failed:
        print(f"check-layers self-test FAILED: {len(failed)} of {cases}", file=sys.stderr)
        return 1
    print(f"check-layers self-test OK: {cases} cases, each red on its planted violation")
    return 0


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if argv:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    files = source(root)
    found = check(root, files)
    for finding in found:
        print(finding, file=sys.stderr)
    if found:
        print(f"check-layers FAILED: {len(found)} finding(s)", file=sys.stderr)
        return 1
    layers = tomllib.loads((root / TABLE).read_text(encoding="utf-8"))["layers"]
    print(f"check-layers OK: {len(files)} modules in {len(layers)} layers, each import along them")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
