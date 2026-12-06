#!/usr/bin/env python3
"""The SDK's files from meridian-schema are the ones its pin gives, unedited,
and the contract number it declares is the bundle's.

`make check-vendored` fetches meridian-schema at SCHEMA_REV, a full commit
SHA, and runs meridian-schema's generators there -- the typed operations' on
the contract bundle (contract/) and boundaries/ alone, and the bounds' on
boundaries/fields.json -- writing the SDK's output into that checkout. This
holds the repository to it, and fails when:

  - a vendored file (the wire bindings, the role suites, the data dictionary,
    the order's transitions, the behaviour cases) differs from
    meridian-schema's, is missing, or is one meridian-schema does not have;
  - a generated file (the typed operations, the role bases and the bounds)
    differs from the fresh generation, is missing, or is one the generator
    does not write, such as a base no role names any longer;
  - SCHEMA_VERSION in src/meridian/client.py is not the bundle's contract
    number, as the bundle's manifest (contract/contract.json) gives it.

Each failure names its file. No copy of contract/ is kept in this
repository: the fetch at the full-SHA pin stands in for one.

Usage:  python3 tools/check_contract.py --schema <dir> | --self-test
Exit:   0 unedited, 1 a file differs or the contract number does not match,
        2 usage
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
# This repository's path: meridian-schema's, at the pin.
VENDORED = {
    "src/meridian/v1": "gen/python/meridian/v1",
    "src/meridian/plugin": "gen/python/meridian/plugin",
    "src/meridian/suites.json": "boundaries/suites.json",
    "src/meridian/fields.json": "boundaries/fields.json",
    "src/meridian/transitions.json": "boundaries/transitions.json",
    "src/meridian/behaviours.json": "boundaries/behaviours.json",
}
# Written by the generators (typed_operations.py --sdk; bounds.py --python), at
# the same path under the checkout.
GENERATED = ("src/meridian/operations.py", "src/meridian/roles/_generated", "src/meridian/bounds.py")
MANIFEST = "contract/contract.json"
DECLARED = "src/meridian/client.py"
DECLARED_LINE = re.compile(r'^SCHEMA_VERSION = "v(\d+)"$', re.M)
FIX = "Run 'make vendor-schema'."


def files_under(root: pathlib.Path) -> set[str]:
    """Every file below a directory, relative to it, bytecode left out."""
    return {p.relative_to(root).as_posix() for p in root.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def compared(ours: pathlib.Path, theirs: pathlib.Path, name: str, what: str, absent: str) -> list[str]:
    """One path here against its source: a file, or a directory file by file."""
    if not theirs.exists():
        return [f"{name}: {absent}"]
    if theirs.is_file():
        if not ours.is_file():
            return [f"{name} is missing"]
        return [] if ours.read_bytes() == theirs.read_bytes() else [f"{name} differs from {what}"]
    want = files_under(theirs)
    have = files_under(ours) if ours.is_dir() else set()
    found = [f"{name}/{rel} is missing" for rel in sorted(want - have)]
    found += [f"{name}/{rel} is not in {what}" for rel in sorted(have - want)]
    found += [f"{name}/{rel} differs from {what}" for rel in sorted(want & have)
              if (ours / rel).read_bytes() != (theirs / rel).read_bytes()]
    return found


def contract_problems(schema: pathlib.Path, sdk: pathlib.Path) -> list[str]:
    try:
        manifest = json.loads((schema / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [f"{MANIFEST}: meridian-schema at the pin has no readable manifest ({error})"]
    number = manifest.get("contract") if isinstance(manifest, dict) else None
    if not isinstance(number, int) or isinstance(number, bool):
        return [f"{MANIFEST}: the bundle's contract number is not a whole number"]
    try:
        declared = DECLARED_LINE.findall((sdk / DECLARED).read_text(encoding="utf-8"))
    except OSError:
        declared = []
    if len(declared) != 1:
        return [f'{DECLARED}: no one line SCHEMA_VERSION = "v<n>"']
    if int(declared[0]) != number:
        return [f"{DECLARED}: SCHEMA_VERSION is v{declared[0]}, the bundle's contract is {number}"]
    return []


def problems(schema: pathlib.Path, sdk: pathlib.Path) -> list[str]:
    found: list[str] = []
    for ours, theirs in VENDORED.items():
        found += compared(sdk / ours, schema / theirs, ours, f"meridian-schema's {theirs}",
                          f"meridian-schema at the pin has no {theirs}")
    for path in GENERATED:
        found += compared(sdk / path, schema / path, path, "the fresh generation",
                          "the generator wrote no such file at the pin")
    return found + contract_problems(schema, sdk)


def _write(root: pathlib.Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _clean(scratch: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """A checkout and a repository that agree, each file a stand-in."""
    schema, sdk = scratch / "schema", scratch / "sdk"
    shared = {
        "v1/sidecar_pb2.py": "sidecar\n", "plugin/v1/operations_pb2.py": "operations\n",
        "bounds.py": "bounds\n", "roles/_generated/__init__.py": "index\n",
        "roles/_generated/data.py": "data\n", "operations.py": "typed\n",
    }
    _write(schema, {"contract/contract.json": json.dumps({"contract": 30}),
                    **{f"gen/python/meridian/{k}": v for k, v in shared.items()
                       if k.startswith(("v1/", "plugin/"))},
                    **{f"src/meridian/{k}": v for k, v in shared.items()
                       if k.startswith(("roles/", "operations", "bounds"))},
                    **{f"boundaries/{k}.json": f"{k}\n"
                       for k in ("suites", "fields", "transitions", "behaviours")}})
    _write(sdk, {**{f"src/meridian/{k}": v for k, v in shared.items()},
                 **{f"src/meridian/{k}.json": f"{k}\n"
                    for k in ("suites", "fields", "transitions", "behaviours")},
                 DECLARED: '"""The client."""\n\nSCHEMA_VERSION = "v30"\n',
                 # Hand-written beside the generated: never compared.
                 "src/meridian/roles/data.py": "hand\n",
                 # Bytecode a test run leaves: never compared.
                 "src/meridian/v1/__pycache__/sidecar_pb2.cpython-312.pyc": "x",
                 "src/meridian/roles/_generated/__pycache__/data.cpython-312.pyc": "x"})
    return schema, sdk


def self_test() -> int:
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as scratch:
        schema, sdk = _clean(pathlib.Path(scratch))
        clean = problems(schema, sdk)
        if clean:
            failures.append(f"the clean tree fails: {clean}")

    def edit(path: str, text: str | None):
        def plant(schema: pathlib.Path, sdk: pathlib.Path) -> None:
            target = sdk / path
            if text is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
        return plant

    def one_byte(path: str):
        def plant(schema: pathlib.Path, sdk: pathlib.Path) -> None:
            target = sdk / path
            data = bytearray(target.read_bytes())
            data[0] ^= 1
            target.write_bytes(bytes(data))
        return plant

    def manifest(document: object):
        def plant(schema: pathlib.Path, sdk: pathlib.Path) -> None:
            (schema / MANIFEST).write_text(json.dumps(document), encoding="utf-8")
        return plant

    def not_generated(path: str):
        def plant(schema: pathlib.Path, sdk: pathlib.Path) -> None:
            (schema / path).unlink()
        return plant

    cases = [
        ("one byte of a generated file", one_byte("src/meridian/operations.py"),
         "src/meridian/operations.py"),
        ("one byte of a role base", one_byte("src/meridian/roles/_generated/data.py"),
         "src/meridian/roles/_generated/data.py"),
        ("a role base the generator does not write",
         edit("src/meridian/roles/_generated/retired.py", "old\n"),
         "src/meridian/roles/_generated/retired.py"),
        ("a generated file missing", edit("src/meridian/operations.py", None),
         "src/meridian/operations.py"),
        ("one byte of the generated bounds", one_byte("src/meridian/bounds.py"),
         "src/meridian/bounds.py"),
        ("one byte of a vendored file", one_byte("src/meridian/suites.json"),
         "src/meridian/suites.json"),
        ("a binding meridian-schema does not have", edit("src/meridian/v1/extra_pb2.py", "x\n"),
         "src/meridian/v1/extra_pb2.py"),
        ("a binding missing", edit("src/meridian/v1/sidecar_pb2.py", None),
         "src/meridian/v1/sidecar_pb2.py"),
        ("a declared contract below the bundle's",
         edit(DECLARED, 'SCHEMA_VERSION = "v29"\n'), DECLARED),
        ("a declared contract above the bundle's",
         edit(DECLARED, 'SCHEMA_VERSION = "v31"\n'), DECLARED),
        ("no declared contract", edit(DECLARED, "VERSION = 30\n"), DECLARED),
        ("a manifest's contract that is not a whole number", manifest({"contract": "30"}),
         MANIFEST),
        ("a checkout the generator did not write into",
         not_generated("src/meridian/operations.py"), "src/meridian/operations.py"),
    ]
    for label, plant, named in cases:
        with tempfile.TemporaryDirectory() as scratch:
            schema, sdk = _clean(pathlib.Path(scratch))
            plant(schema, sdk)
            found = problems(schema, sdk)
            if not any(line.startswith(named) for line in found):
                failures.append(f"{label} passes, or fails without naming {named}: {found}")

    if failures:
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"check-contract self-test FAILED: {len(failures)}", file=sys.stderr)
        return 1
    print(f"check-contract self-test OK: the clean tree passes, {len(cases)} planted edits each fail "
          "naming their file")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Hold the SDK's vendored and generated files, and its declared contract "
                    "number, to meridian-schema at its pin.")
    parser.add_argument("--schema", help="meridian-schema checked out at SCHEMA_REV, with the "
                                         "generator's SDK output written into it")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.schema:
        parser.error("name the checkout: --schema <dir>")
    found = problems(pathlib.Path(args.schema), ROOT)
    if found:
        print("check-contract FAILED: not meridian-schema at the pin:", file=sys.stderr)
        for line in found:
            print(f"  {line}", file=sys.stderr)
        print(f"  {FIX}", file=sys.stderr)
        return 1
    count = len(files_under(pathlib.Path(args.schema) / GENERATED[1])) + 1
    print(f"check-contract OK: the wire bindings and the contract's JSON are meridian-schema's at the pin, "
          f"{count} typed-operations files and the bounds its generators' there, and SCHEMA_VERSION "
          "is the bundle's contract")
    return 0


if __name__ == "__main__":
    sys.exit(main())
