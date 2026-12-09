#!/usr/bin/env python3
"""The code-structure rules' checks (standing rules adopted 2026-11-20; each
repository's CLAUDE.md lists those it runs). Core, the SDK and the CLI each
hold a copy, and the copies are not the same file. A check two copies share
is the same in both, function for function, kept so by hand: a change to one
goes to the other in the same piece of work, and nothing checks that yet.
`check_baselines`, `main` and the self-test differ, since each copy watches
its own repository's baselines. Standard library only.

    python3 tools/code_structure.py interims [--write]
    python3 tools/code_structure.py pins
    python3 tools/code_structure.py shellouts
    python3 tools/code_structure.py size --base <ref>
    python3 tools/code_structure.py failing-first --base <ref>
    python3 tools/code_structure.py licences
    python3 tools/code_structure.py write-paths
    python3 tools/code_structure.py baselines --base <ref>
    python3 tools/code_structure.py --self-test

Each reads its settings from tools/code-structure.toml:

    roadmap_version   the version this repository is building (S4), e.g. "v31a"
    interims_register the register S4 writes from the markers
    pins_allowlist    S5's listed exceptions, each with its INTERIM marker
    shellouts         S9: the source globs counted, and the baseline file
    size_baseline     S2: the files over the limit today, with their lines
    size_exempt       S2: generated and vendored globs
    licence_scan      S10: the globs that ship under Apache-2.0
    write_paths       S11: the modules that are write paths (globs)
    layers_table      S1: the import layers' table, a baseline (the SDK)
    clock_baseline    S12: each file's count of time sites, a ratchet (the SDK)
    notice            S10: true where NOTICE must ship beside LICENSE

S4  INTERIM(vNN): reason. A marker is `INTERIM(` then a version (v31a, v32),
    `):` and a reason. A marker whose version is the roadmap version or
    earlier fails: its stop-gap was due. The register is generated from the
    markers and a stale one fails, as a generated file does (S3). Moving a
    marker to a later version needs the product owner's word and a
    `Baseline-Change:` trailer naming the marker (`baselines` reads the
    register at the base: a marker of the same file and reason at a later
    version now has moved).
S5  A dependency on another repository is an immutable reference: a released
    version or a full commit SHA, never a branch or a sibling checkout. Read
    in Cargo.toml (git rev, no branch or tag, no path outside the repo),
    pyproject.toml (git+ URLs at a full SHA) and .github/workflows (`uses:`
    at a version or a full SHA; a checkout of another repository at a full
    SHA or a version). An exception is listed with its INTERIM marker.
S9  The CLI's shelled-out kubectl and helm calls, counted in its source; the
    count may not grow, and a lower one lowers the baseline.
S2  A hand-written file over 1,500 lines, per change against the merge base
    with <ref>: a listed one grows only where a line `Size-Exception: <path>:
    <reason>` in the change's commits names it; a new one, or one crossing
    the limit, fails with no trailer route. A row names a file over the limit
    when the rule was adopted, at its figure then or its lowest since; it is
    the list a `Size-Exception:` may name, and is never raised.
S7  Every `Failing-First: <file>::<test name>` line in the change names a
    test found in a file that is there and that the change touches; a fix,
    a branch whose name starts `fix-` (GITHUB_HEAD_REF in CI), carries one.
S11 In a module write_paths lists, a non-blocking send or acquire (Python's
    put_nowait, acquire(False), a .locked() test; Rust's try_send,
    try_reserve, try_acquire(_owned), try_lock) carries `S11: counted
    <where>; re-sent by <who>` in a comment on its line or above its
    statement. Removing a write path needs a `Baseline-Change:` line naming it.
S10 What ships under Apache-2.0 (licence_scan) carries no GPL or AGPL
    licence text; where notice is set, NOTICE ships beside LICENSE.
    Baselines and allowlists change only in a commit with a
    `Baseline-Change:` trailer saying why, and a ratchet's baseline only goes
    down.

Exit: 0 holds, 1 broken (each finding said), 2 asked wrongly.
"""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

LIMIT = 1500
MARKER = re.compile(r"INTERIM\((v\d+[a-z]?)\)(:\s*\S.*)?")
SHA = re.compile(r"^[0-9a-f]{40}$")
VERSION = re.compile(r"^v?\d+(\.\d+)*$")
TRAILER = "Baseline-Change:"


def version_key(version: str) -> tuple[int, str]:
    m = re.fullmatch(r"v(\d+)([a-z]?)", version)
    if not m:
        raise ValueError(f"{version!r} is not a roadmap version (v31a, v32)")
    return int(m.group(1)), m.group(2)


def tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"code-structure: git ls-files: {out.stderr.strip()}")
    return [line for line in out.stdout.splitlines() if (root / line).is_file()]


def matches(path: str, globs: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, glob) for glob in globs)


def text_of(root: Path, path: str) -> str | None:
    try:
        return (root / path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


# ── S4 ──────────────────────────────────────────────────────────────────────


def markers(root: Path, files: list[str], skip: list[str]) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Each marker as (version, place, reason), and each malformed one said."""
    found, malformed = [], []
    for path in files:
        if matches(path, skip):
            continue
        text = text_of(root, path)
        if text is None or "INTERIM(v" not in text:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for m in MARKER.finditer(line):
                if not m.group(2):
                    malformed.append(f"S4: {path}:{n}: INTERIM({m.group(1)}) names no reason; "
                                     f"write `INTERIM({m.group(1)}): <why, and what ends it>`")
                    continue
                reason = m.group(2)[1:].strip().rstrip("*/#-> ").strip()
                found.append((m.group(1), f"{path}:{n}", reason))
    return found, malformed


def register(found: list[tuple[str, str, str]], version: str) -> str:
    lines = [f"# Interims (S4), generated from the INTERIM(vNN) markers by "
             f"`tools/code_structure.py interims --write`. Roadmap version: {version}.",
             "# version\tplace\treason"]
    for v, place, reason in sorted(found, key=lambda f: (version_key(f[0]), f[1])):
        lines.append(f"{v}\t{place}\t{reason}")
    return "\n".join(lines) + "\n"


def check_interims(root: Path, cfg: dict, write: bool) -> list[str]:
    version = cfg["roadmap_version"]
    version_key(version)
    out = root / cfg["interims_register"]
    found, failures = markers(root, tracked(root), [cfg["interims_register"], "tools/code_structure.py"])
    for v, place, reason in found:
        if version_key(v) <= version_key(version):
            failures.append(f"S4: {place}: INTERIM({v}) is due: the roadmap version is {version}. "
                            "End the stop-gap, or move its version with the product owner's word "
                            "and a trailer saying so")
    wanted = register(found, version)
    if write:
        out.write_text(wanted, encoding="utf-8")
    elif text_of(root, cfg["interims_register"]) != wanted:
        failures.append(f"S4: {cfg['interims_register']} is not the markers' register; run "
                        "`python3 tools/code_structure.py interims --write`")
    return failures


def moved_interims(root: Path, cfg: dict, base: str) -> list[tuple[str, str, str]]:
    """Each marker now at a later version than the base's register held it,
    as (place, version then, version now). A marker is the same one when its
    file and reason are."""
    then: dict[tuple[str, str], str] = {}
    for line in git(root, "show", f"{base}:{cfg['interims_register']}").splitlines():
        parts = line.split("\t")
        if line.startswith("#") or len(parts) != 3:
            continue
        version, place, reason = parts
        then[(place.rsplit(":", 1)[0], reason)] = version
    found, _ = markers(root, tracked(root), [cfg["interims_register"], "tools/code_structure.py"])
    moved = []
    for version, place, reason in found:
        was = then.get((place.rsplit(":", 1)[0], reason))
        if was and version_key(version) > version_key(was):
            moved.append((place, was, version))
    return moved


# ── S5 ──────────────────────────────────────────────────────────────────────


def cargo_pins(path: str, text: str) -> list[str]:
    failures = []
    data = tomllib.loads(text)
    tables = []
    for key in ("dependencies", "dev-dependencies", "build-dependencies"):
        tables.append((key, data.get(key, {})))
        tables.append((f"workspace.{key}", data.get("workspace", {}).get(key, {})))
    for target, spec in data.get("target", {}).items():
        for key in ("dependencies", "dev-dependencies", "build-dependencies"):
            tables.append((f"target.{target}.{key}", spec.get(key, {})))
    for where, table in tables:
        for name, dep in table.items():
            if not isinstance(dep, dict):
                continue
            if "git" in dep:
                if "branch" in dep or "tag" in dep or not SHA.match(str(dep.get("rev", ""))):
                    failures.append(f"S5: {path} [{where}] {name}: a git dependency at "
                                    f"{dep.get('branch') or dep.get('tag') or dep.get('rev') or 'its default branch'}; "
                                    "pin `rev` to a full commit SHA")
            if "path" in dep and str(dep["path"]).startswith(".."):
                failures.append(f"S5: {path} [{where}] {name}: a sibling checkout ({dep['path']}); "
                                "depend on a release or a full commit SHA")
    return failures


def pyproject_pins(path: str, text: str) -> list[str]:
    failures = []
    data = tomllib.loads(text)
    project = data.get("project", {})
    deps = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        deps += extra
    for group in data.get("dependency-groups", {}).values():
        deps += [d for d in group if isinstance(d, str)]
    for dep in deps:
        if "git+" in dep:
            ref = dep.rsplit("@", 1)[-1] if dep.count("@") >= 2 else ""
            if not SHA.match(ref.split("#")[0]):
                failures.append(f"S5: {path}: {dep}: a git dependency not at a full commit SHA")
        if "file:" in dep or re.search(r"@\s*\.\.?/", dep):
            failures.append(f"S5: {path}: {dep}: a sibling checkout")
    return failures


def workflow_pins(path: str, text: str, own: str) -> list[str]:
    failures = []
    steps = re.split(r"\n(?=\s*- )", text)
    for step in steps:
        for m in re.finditer(r"uses:\s*([^\s#'\"]+)", step):
            used = m.group(1)
            if used.startswith(("./", "docker://")):
                continue
            ref = used.rsplit("@", 1)[-1] if "@" in used else ""
            if not (SHA.match(ref) or VERSION.match(ref)):
                failures.append(f"S5: {path}: uses {used}: not a released version or a full SHA")
        repo = re.search(r"\brepository:\s*['\"]?([\w.-]+/[\w.-]+)", step)
        if repo and repo.group(1) != own:
            ref = re.search(r"\bref:\s*['\"]?([^\s'\"#]+)", step)
            value = ref.group(1) if ref else "its default branch"
            if not (SHA.match(value) or VERSION.match(value)):
                failures.append(f"S5: {path}: checks out {repo.group(1)} at {value}: not a "
                                "released version or a full SHA")
    return failures


def check_pins(root: Path, cfg: dict) -> list[str]:
    failures = []
    own = cfg["repository"]
    for path in tracked(root):
        name = Path(path).name
        text = text_of(root, path)
        if text is None:
            continue
        if name == "Cargo.toml":
            failures += cargo_pins(path, text)
        elif name == "pyproject.toml" and not matches(path, cfg.get("pins_skip", [])):
            failures += pyproject_pins(path, text)
        elif path.startswith(".github/workflows/") and name.endswith((".yml", ".yaml")):
            failures += workflow_pins(path, text, own)
    listed = cfg.get("pins_allowlist")
    allowed: list[str] = []
    if listed and (root / listed).exists():
        for n, line in enumerate((root / listed).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            entry, _, why = line.partition(" # ")
            if not MARKER.search(why) or not MARKER.search(why).group(2):
                failures.append(f"S5: {listed}:{n}: an exception with no `INTERIM(vNN): reason`")
            allowed.append(entry.strip())
    return [f for f in failures if not any(a and a in f for a in allowed)]


# ── S9 ──────────────────────────────────────────────────────────────────────

SHELL_OUT = re.compile(r"\"(kubectl|helm)\"")


def shellout_count(root: Path, cfg: dict) -> int:
    spec = cfg["shellouts"]
    count = 0
    for path in tracked(root):
        if matches(path, spec["count"]) and not matches(path, spec.get("skip", [])):
            count += len(SHELL_OUT.findall(text_of(root, path) or ""))
    return count


def check_shellouts(root: Path, cfg: dict) -> list[str]:
    baseline = int((root / cfg["shellouts"]["baseline"]).read_text().split()[0])
    count = shellout_count(root, cfg)
    if count > baseline:
        return [f"S9: {count} shelled-out kubectl and helm calls, above the baseline of {baseline} "
                f"({cfg['shellouts']['baseline']}): call the deployment's API instead"]
    if count < baseline:
        return [f"S9: {count} shelled-out kubectl and helm calls, below the baseline of {baseline}: "
                f"lower {cfg['shellouts']['baseline']} to {count}, with a `{TRAILER}` trailer"]
    return []


# ── S2 ──────────────────────────────────────────────────────────────────────


def sizes(root: Path, cfg: dict) -> dict[str, int]:
    out = {}
    for path in tracked(root):
        if matches(path, cfg.get("size_exempt", [])):
            continue
        text = text_of(root, path)
        if text is not None:
            lines = text.count("\n")
            if lines > LIMIT:
                out[path] = lines
    return out


def read_size_baseline(root: Path, cfg: dict) -> dict[str, int]:
    held = {}
    for line in (root / cfg["size_baseline"]).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            path, lines = line.split("\t")
            held[path] = int(lines)
    return held


SIZE_EXCEPTION = re.compile(r"^Size-Exception:\s*(\S+?):\s+(\S.*)$")


def lines_at(root: Path, rev: str, path: str) -> int | None:
    """`path`'s lines at `rev`, or None where it is not there (or not text)."""
    out = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{path}"], capture_output=True)
    if out.returncode != 0:
        return None
    try:
        return out.stdout.decode("utf-8").count("\n")
    except UnicodeDecodeError:
        return None


def change_base(root: Path, base: str) -> str | None:
    """Where this change left `base`: their merge base, or None where `base`
    is not a commit here."""
    if not git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"):
        return None
    return git(root, "merge-base", base, "HEAD").strip() or None


def range_lines(root: Path, base: str, prefix: str) -> list[str]:
    """Each line of the change's commit messages (`base`..HEAD) that starts
    with `prefix`."""
    return [line.strip() for line in git(root, "log", "--format=%B", f"{base}..HEAD").splitlines()
            if line.strip().startswith(prefix)]


def renamed_from(root: Path, since: str) -> dict[str, str]:
    """Each path at HEAD that a rename since `since` brought, to the path it had."""
    found = {}
    for line in git(root, "diff", "-M", "--name-status", since, "HEAD").splitlines():
        parts = line.split("\t")
        if parts[0].startswith("R") and len(parts) == 3:
            found[parts[2]] = parts[1]
    return found


def check_size(root: Path, cfg: dict, base: str) -> tuple[list[str], list[str]]:
    """S2, per change (decisions/038): against the merge base with `base`, a
    listed file may grow only where a `Size-Exception: <path>: <reason>` line
    in the change's commits names it; a new file over the limit, or one that
    crosses it, has no trailer route. The failures, and a note per row the
    file has passed, so the gap is seen."""
    since = change_base(root, base)
    if since is None:
        return [f"S2: the base {base} is not a commit here, so what changed cannot be read: fetch it"], []
    held = read_size_baseline(root, cfg)
    listed = set(held)
    was = git(root, "show", f"{since}:{cfg['size_baseline']}")
    listed |= {l.split("\t")[0] for l in was.splitlines() if l.strip() and not l.startswith("#")}
    failures, named = [], set()
    for line in range_lines(root, base, "Size-Exception:"):
        m = SIZE_EXCEPTION.match(line)
        if not m:
            failures.append(f"S2: `{line}` is not `Size-Exception: <path>: <reason>`, one line per file")
        elif m.group(1) not in listed:
            failures.append(f"S2: `{line}` names {m.group(1)}, which has no row in {cfg['size_baseline']}; "
                            "only a listed file may grow, and any other is split")
        else:
            named.add(m.group(1))
    moved = renamed_from(root, since)
    now = sizes(root, cfg)
    for path, lines in sorted(now.items()):
        before = lines_at(root, since, moved.get(path, path))
        if before is None or before <= LIMIT:
            how = "is new" if before is None else f"had {before} at the merge base"
            failures.append(f"S2: {path} has {lines} lines, over {LIMIT}, and {how}: a file under the "
                            "limit stays under it, with no trailer route; split it")
        elif path not in held:
            failures.append(f"S2: {path} has {lines} lines, over {LIMIT}, and is not in "
                            f"{cfg['size_baseline']}: split it")
        elif lines > before and path not in named:
            failures.append(f"S2: {path} grew from {before} to {lines} lines in this change, over {LIMIT}; "
                            f"a line `Size-Exception: {path}: <reason>` in its commits names a growth")
    notes = [f"S2: {path} has {now[path]} lines today; its row is {row}"
             for path, row in sorted(held.items()) if now.get(path, 0) > row]
    return failures, notes


# ── S7 ──────────────────────────────────────────────────────────────────────

FAILING_FIRST = re.compile(r"^Failing-First:\s*(\S+?)::([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)(\[[^\]]*\])?$")


def branch_of(root: Path) -> str:
    """The branch this change is on: CI's head ref, else the local branch."""
    return os.environ.get("GITHUB_HEAD_REF") or git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()


def check_failing_first(root: Path, base: str, branch: str) -> list[str]:
    """S7's trailer check (decisions/038): every `Failing-First:` line in the
    change is `Failing-First: <file>::<test name>`, its file there at the head,
    the name in it, and the file touched by the change; a fix, a branch named
    `fix-...`, carries one."""
    since = change_base(root, base)
    if since is None:
        return [f"S7: the base {base} is not a commit here, so what changed cannot be read: fetch it"]
    touched = set(git(root, "diff", "--name-only", since, "HEAD").split())
    lines = range_lines(root, base, "Failing-First:")
    failures = []
    for line in lines:
        m = FAILING_FIRST.match(line)
        if not m:
            failures.append(f"S7: `{line}` is not `Failing-First: <file>::<test name>`")
            continue
        path, test = m.group(1), m.group(2)
        text = text_of(root, path) if (root / path).is_file() else None
        if text is None:
            failures.append(f"S7: `{line}` names {path}, which is not a file here")
            continue
        missing = [part for part in test.split("::") if not re.search(rf"\b{re.escape(part)}\b", text)]
        if missing:
            failures.append(f"S7: `{line}`: {path} holds no {missing[-1]}")
        if path not in touched:
            failures.append(f"S7: `{line}`: this change does not touch {path}, so its test is not the fix's")
    if branch.startswith("fix-") and not lines:
        failures.append(f"S7: the branch {branch} is a fix, and no `Failing-First: <file>::<test name>` line "
                        "in its commits names the test it made pass")
    return failures


# ── S11 ─────────────────────────────────────────────────────────────────────

# A non-blocking send or acquire: each language's tokens, and its comment.
NON_BLOCKING = {
    ".py": (re.compile(r"\.put_nowait\(|\.acquire\(\s*(?:blocking\s*=\s*)?False\s*\)|\.locked\(\)"), "#"),
    ".rs": (re.compile(r"\b(?:try_send|try_reserve|try_acquire|try_acquire_owned|try_lock)\s*\("), "//"),
}
S11_LINE = re.compile(r"S11: counted \S.*; re-sent by \S")


def check_write_paths(root: Path, cfg: dict) -> list[str]:
    """S11 (decisions/038): in a module `write_paths` lists, a non-blocking send
    or acquire is refused unless its line, or the comment above its statement,
    says `S11: counted <where>; re-sent by <who>`."""
    failures = []
    for path in tracked(root):
        kind = NON_BLOCKING.get(Path(path).suffix)
        if kind is None or not matches(path, cfg.get("write_paths", [])):
            continue
        token, mark = kind
        lines = (text_of(root, path) or "").splitlines()
        for n, line in enumerate(lines):
            code, _, said = line.partition(mark)
            found = token.search(code)
            if not found:
                continue
            if S11_LINE.search(said) or said_above(lines, n, mark):
                continue
            failures.append(f"S11: {path}:{n + 1}: `{found.group(0).strip('.(')}` on a write path, with no "
                            f"`{mark} S11: counted <where>; re-sent by <who>` on its line or above its "
                            "statement: name where the loss is counted and re-sent, or block")
    return failures


def said_above(lines: list[str], n: int, mark: str) -> bool:
    """Whether the comment lines above line `n`'s statement say S11's line: up
    through the statement's earlier lines, then the comment block over it."""
    i = n - 1
    while i >= 0 and lines[i].rstrip().endswith(("(", ",", "\\", "[", "{", "=")):
        i -= 1
    while i >= 0 and lines[i].strip().startswith(mark):
        if S11_LINE.search(lines[i]):
            return True
        i -= 1
    return False


# ── S10 ─────────────────────────────────────────────────────────────────────

COPYLEFT = re.compile(r"GNU (Affero )?General Public License|SPDX-License-Identifier:\s*\(?\s*A?GPL")


def check_licences(root: Path, cfg: dict) -> list[str]:
    """What licence_scan names ships under Apache-2.0, whatever this
    repository's own licence: no GPL or AGPL text in it. With notice set,
    NOTICE ships beside LICENSE."""
    failures = []
    files = tracked(root)
    if cfg.get("notice") and "NOTICE" not in files:
        failures.append("S10: no NOTICE beside LICENSE")
    for path in files:
        if path == "LICENSE" or not matches(path, cfg.get("licence_scan", [])):
            continue
        text = text_of(root, path)
        if text and COPYLEFT.search(text):
            failures.append(f"S10: {path} carries a GPL or AGPL licence, and it ships under "
                            "Apache-2.0")
    return failures


# ── Baselines change in the open ────────────────────────────────────────────


def git(root: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return out.stdout if out.returncode == 0 else ""


def read_rows(text: str) -> dict[str, int]:
    """A ratchet's rows, `<path>\t<figure>`, comments and blanks skipped."""
    return {l.split("\t")[0]: int(l.split("\t")[1]) for l in text.splitlines()
            if l.strip() and not l.startswith("#")}


def check_baselines(root: Path, cfg: dict, base: str) -> list[str]:
    files = [cfg["size_baseline"], cfg["interims_register"]]
    for key in ("pins_allowlist", "layers_table", "clock_baseline"):
        if cfg.get(key):
            files.append(cfg[key])
    if cfg.get("shellouts"):
        files.append(cfg["shellouts"]["baseline"])
    if not git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"):
        return [f"the base {base} is not a commit here, so what changed cannot be read: fetch it"]
    changed = set(git(root, "diff", "--name-only", f"{base}...HEAD").split())
    watched = [f for f in files if f in changed and f != cfg["interims_register"]]
    failures = []
    if watched and TRAILER not in git(root, "log", "--format=%B", f"{base}..HEAD"):
        failures.append(f"{', '.join(watched)} changed with no `{TRAILER}` trailer saying why")
    if cfg.get("shellouts") and cfg["shellouts"]["baseline"] in watched:
        before = git(root, "show", f"{base}:{cfg['shellouts']['baseline']}").split()
        after = (root / cfg["shellouts"]["baseline"]).read_text().split()
        if before and after and int(after[0]) > int(before[0]):
            failures.append(f"S9: the baseline rose from {before[0]} to {after[0]}; it only goes down")
    # A ratchet's rows only go down, and a file it doesn't list may not join
    # it; a ratchet new on this branch starts at today's figures.
    for rule, key in (("S2", "size_baseline"), ("S12", "clock_baseline")):
        name = cfg.get(key)
        was = git(root, "show", f"{base}:{name}") if name else ""
        if name in watched and was:
            old = read_rows(was)
            for path, figure in read_rows((root / name).read_text(encoding="utf-8")).items():
                if figure > old.get(path, 0):
                    failures.append(f"{rule}: {name} raises {path} to {figure}; it only goes down")
    trailers = [line for line in git(root, "log", "--format=%B", f"{base}..HEAD").splitlines()
                if line.startswith(TRAILER)]
    was_cfg = git(root, "show", f"{base}:tools/code-structure.toml")
    if was_cfg:
        removed = set(tomllib.loads(was_cfg).get("write_paths", [])) - set(cfg.get("write_paths", []))
        for glob in sorted(removed):
            if not any(glob in line for line in trailers):
                failures.append(f"S11: write_paths no longer lists {glob}, with no `{TRAILER}` trailer "
                                "line naming it; a write path stays listed while it writes")
    for place, was, now in moved_interims(root, cfg, base):
        if not any(f"INTERIM({was})" in line for line in trailers):
            failures.append(f"S4: {place}: INTERIM({was}) moved to INTERIM({now}) with no "
                            f"`{TRAILER}` trailer line naming INTERIM({was}); moving a marker's "
                            "version needs the product owner's word and a trailer saying so")
    return failures


# ── self-test: each check red on a planted violation ────────────────────────


def self_test() -> int:
    cases, failed = 0, []

    def expect(name: str, cond: bool) -> None:
        nonlocal cases
        cases += 1
        if not cond:
            failed.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        cfg = {"repository": "open-meridian/x", "roadmap_version": "v31a",
               "interims_register": "tools/interims.tsv", "size_baseline": "tools/size.tsv",
               "pins_allowlist": "tools/pins.txt", "notice": True,
               "licence_scan": ["src/*"], "size_exempt": ["gen/*"],
               "shellouts": {"count": ["src/*.rs"], "skip": ["src/*tests.rs"],
                             "baseline": "tools/shellouts.txt"}}

        def write(path: str, text: str) -> None:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text, encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", path], check=True)

        write("src/a.rs", 'run("kubectl", &[]);\n// INTERIM(v33): the conductor\'s API, then gone\n')
        write("src/a_tests.rs", 'run("helm", &[]);\n')
        write("tools/shellouts.txt", "1\n")
        write("tools/size.tsv", "# path\tlines\nsrc/big.py\t1600\n")
        write("src/big.py", "x\n" * 1600)
        write("tools/pins.txt", "")
        write("NOTICE", "n\n")
        write("Cargo.toml", '[dependencies]\nc = { git = "https://x/c", rev = "' + "a" * 40 + '" }\n')
        write(".github/workflows/ci.yml", "steps:\n  - uses: actions/checkout@v4\n")
        write("tools/interims.tsv", "")
        check_interims(root, cfg, write=True)
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)

        expect("S4 holds on a later marker", check_interims(root, cfg, False) == [])
        expect("S9 holds at its baseline, tests not counted", check_shellouts(root, cfg) == [])
        expect("S5 holds on a SHA and a version", check_pins(root, cfg) == [])
        expect("S10 holds", check_licences(root, cfg) == [])

        write("src/b.rs", "// INTERIM(v31a): due now\n// INTERIM(v40)\n")
        found = check_interims(root, cfg, False)
        expect("S4: a due marker fails", any("INTERIM(v31a) is due" in f for f in found))
        expect("S4: a marker with no reason fails", any("names no reason" in f for f in found))
        expect("S4: a stale register fails", any("is not the markers' register" in f for f in found))
        (root / "src/b.rs").unlink()
        subprocess.run(["git", "-C", str(root), "rm", "-q", "--cached", "src/b.rs"], check=True)

        write("src/c.rs", 'run("helm", &["list"]);\n')
        expect("S9: one more call fails", any("above the baseline" in f for f in check_shellouts(root, cfg)))
        write("src/c.rs", "")
        write("src/a.rs", "// INTERIM(v33): the conductor's API, then gone\n")
        expect("S9: one fewer asks to lower the baseline",
               any("below the baseline" in f for f in check_shellouts(root, cfg)))
        write("src/a.rs", 'run("kubectl", &[]);\n// INTERIM(v33): the conductor\'s API, then gone\n')

        write("Cargo.toml", '[dependencies]\nc = { git = "https://x/c", branch = "main" }\n'
                            'd = { path = "../d" }\n')
        write(".github/workflows/ci.yml", "steps:\n  - uses: o/a@main\n  - uses: actions/checkout@v4\n"
                                          "    with:\n      repository: o/b\n      ref: main\n")
        write("pyproject.toml", '[project]\ndependencies = ["m @ git+https://x/m@main"]\n')
        found = check_pins(root, cfg)
        expect("S5: a git branch fails", any("[dependencies] c" in f for f in found))
        expect("S5: a sibling checkout fails", any("sibling checkout" in f and "../d" in f for f in found))
        expect("S5: an action at a branch fails", any("uses o/a@main" in f for f in found))
        expect("S5: another repository checked out at a branch fails",
               any("checks out o/b at main" in f for f in found))
        expect("S5: a pyproject git dependency at a branch fails", any("pyproject.toml" in f for f in found))
        write("tools/pins.txt", "uses o/a@main # INTERIM(v33): o/a has no release yet\n"
                                "checks out o/b # no marker\n")
        found = check_pins(root, cfg)
        expect("S5: a listed exception with its marker is allowed",
               not any("uses o/a@main" in f for f in found))
        expect("S5: a listed exception with no marker fails", any("no `INTERIM" in f for f in found))
        write("Cargo.toml", "")
        write("pyproject.toml", "")
        write(".github/workflows/ci.yml", "")

        write("src/copied.py", "# SPDX-License-Identifier: AGPL-3.0-or-later\n")
        expect("S10: an AGPL file in an Apache repository fails",
               any("src/copied.py" in f for f in check_licences(root, cfg)))
        (root / "NOTICE").unlink()
        subprocess.run(["git", "-C", str(root), "rm", "-q", "--cached", "NOTICE"], check=True)
        expect("S10: a missing NOTICE fails", any("NOTICE" in f for f in check_licences(root, cfg)))

        env = ["-c", "user.name=t", "-c", "user.email=t@t"]
        write("tools/shellouts.txt", "1\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "base"], check=True)
        write("tools/more.tsv", "")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "empty"], check=True)
        cfg_new = dict(cfg, size_baseline="tools/new-size.tsv")
        write("tools/new-size.tsv", "src/big.py\t1700\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm",
                        "start\n\nBaseline-Change: today's figures"], check=True)
        expect("a baseline new on the branch starts at today's figures",
               check_baselines(root, cfg_new, "HEAD~1") == [])
        write("tools/new-size.tsv", "src/big.py\t1800\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm",
                        "grow\n\nBaseline-Change: grew"], check=True)
        expect("S2: a baseline entry may not rise, trailer or not",
               any("raises src/big.py to 1800" in f for f in check_baselines(root, cfg_new, "HEAD~1")))
        cfg_clock = dict(cfg_new, clock_baseline="tools/clock.tsv")
        write("tools/clock.tsv", "src/a.py\t2\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "clock\n\nBaseline-Change: x"], check=True)
        write("tools/clock.tsv", "src/a.py\t3\nsrc/b.py\t1\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "more\n\nBaseline-Change: x"], check=True)
        found = check_baselines(root, cfg_clock, "HEAD~1")
        expect("S12: a clock row may not rise", any("raises src/a.py to 3" in f for f in found))
        expect("S12: a file may not join the clock ratchet", any("raises src/b.py to 1" in f for f in found))
        write("tools/shellouts.txt", "2\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "raise it"], check=True)
        found = check_baselines(root, cfg, "HEAD~1")
        expect("a baseline changed with no trailer fails", any("no `Baseline-Change:`" in f for f in found))
        expect("a ratchet's baseline may not rise", any("only goes down" in f for f in found))
        write("tools/shellouts.txt", "0\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm",
                        "lower it\n\nBaseline-Change: two calls moved to the API"], check=True)
        expect("a lowered baseline with its trailer holds", check_baselines(root, cfg, "HEAD~1") == [])
        expect("a base that is not there fails rather than passing unread",
               any("not a commit here" in f for f in check_baselines(root, cfg, "origin/nowhere")))

        def move(version: str, message: str) -> None:
            write("src/a.rs", f'run("kubectl", &[]);\n// INTERIM({version}): the conductor\'s API, then gone\n')
            check_interims(root, cfg, write=True)
            subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
            subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", message], check=True)

        move("v34", "later")
        expect("S4: a marker moved to a later version with no trailer fails",
               any("INTERIM(v33) moved to INTERIM(v34)" in f for f in check_baselines(root, cfg, "HEAD~1")))
        subprocess.run(["git", *env, "-C", str(root), "commit", "-q", "--amend", "-m",
                        "later\n\nBaseline-Change: the size baseline, lowered"], check=True)
        expect("S4: a trailer that names no INTERIM marker does not cover a move",
               any("moved to INTERIM(v34)" in f for f in check_baselines(root, cfg, "HEAD~1")))
        subprocess.run(["git", *env, "-C", str(root), "commit", "-q", "--amend", "-m",
                        "later\n\nBaseline-Change: INTERIM(v40) to v41, on the product owner's word"],
                       check=True)
        expect("S4: a trailer naming another marker does not cover a move",
               any("moved to INTERIM(v34)" in f for f in check_baselines(root, cfg, "HEAD~1")))
        subprocess.run(["git", *env, "-C", str(root), "commit", "-q", "--amend", "-m",
                        "later\n\nBaseline-Change: INTERIM(v33) to v34, on the product owner's word"],
                       check=True)
        expect("S4: a marker moved with its trailer holds", check_baselines(root, cfg, "HEAD~1") == [])
        move("v32", "sooner")
        expect("S4: a marker brought sooner needs no trailer", check_baselines(root, cfg, "HEAD~1") == [])

        # S2 per change, and S7's trailer, each on a change of its own off `trunk`.
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "-b", "trunk"], check=True)
        sized = dict(cfg, size_baseline="tools/size.tsv")

        def change(files: dict[str, str], message: str) -> None:
            subprocess.run(["git", "-C", str(root), "checkout", "-q", "-B", "change", "trunk"], check=True)
            for path, text in files.items():
                write(path, text)
            subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", message], check=True)

        change({"src/small.py": "x\n"}, "a small change")
        expect("S2 is quiet on a change that grows nothing over the limit",
               check_size(root, sized, "trunk")[0] == [])
        change({"src/big.py": "x\n" * 1601}, "grow it")
        expect("S2: a listed file that grew with no trailer fails",
               any("grew from 1600 to 1601" in f for f in check_size(root, sized, "trunk")[0]))
        change({"src/big.py": "x\n" * 1601}, "grow it\n\nSize-Exception: src/big.py: one more case")
        expect("S2: a listed file that grew with a trailer naming it holds",
               check_size(root, sized, "trunk")[0] == [])
        expect("S2: a row the file has passed is noted", any("its row is 1600" in n for n in
                                                             check_size(root, sized, "trunk")[1]))
        change({"src/big.py": "x\n" * 1601, "src/other.py": "x\n"},
               "grow it\n\nSize-Exception: src/other.py: not the file that grew")
        found = check_size(root, sized, "trunk")[0]
        expect("S2: a trailer naming another file does not cover a growth",
               any("grew from 1600 to 1601" in f for f in found))
        expect("S2: a trailer naming an unlisted file fails", any("names src/other.py" in f for f in found))
        change({"src/big.py": "x\n" * 1601}, "grow it\n\nSize-Exception: src/big.py grows by one")
        expect("S2: a trailer in another form fails",
               any("is not `Size-Exception: <path>: <reason>`" in f for f in check_size(root, sized, "trunk")[0]))
        change({"src/new.py": "x\n" * 1501}, "a new file\n\nSize-Exception: src/new.py: big")
        expect("S2: a new file over the limit fails, trailer or not",
               any("src/new.py has 1501 lines" in f and "is new" in f for f in check_size(root, sized, "trunk")[0]))
        change({"src/a_tests.rs": "x\n" * 1501}, "cross it\n\nSize-Exception: src/a_tests.rs: crossed")
        expect("S2: a file crossing the limit has no trailer route",
               any("had 1 at the merge base" in f for f in check_size(root, sized, "trunk")[0]))
        write("gen/huge.py", "x\n" * 5000)
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "generated"], check=True)
        expect("S2: a generated file is exempt",
               not any("gen/huge.py" in f for f in check_size(root, sized, "trunk")[0]))
        expect("S2: a base that is not there fails rather than passing unread",
               any("not a commit here" in f for f in check_size(root, sized, "origin/nowhere")[0]))

        test_file = "src/a_tests.rs"
        change({test_file: "fn keeps_the_fill() {}\n"}, "fix\n\nFailing-First: src/a_tests.rs::keeps_the_fill")
        expect("S7: a fix naming its test, in a file it touches, holds",
               check_failing_first(root, "trunk", "fix-the-fill") == [])
        change({"src/c.rs": "// c\n"}, "fix, no line")
        expect("S7: a fix with no Failing-First line fails",
               any("is a fix" in f for f in check_failing_first(root, "trunk", "fix-the-fill")))
        expect("S7: a change that is not a fix needs no line",
               check_failing_first(root, "trunk", "the-fill") == [])
        change({test_file: "fn keeps_the_fill() {}\n"}, "fix\n\nFailing-First: src/a_tests.rs::no_such_test")
        expect("S7: a line naming a test that isn't there fails",
               any("holds no no_such_test" in f for f in check_failing_first(root, "trunk", "fix-x")))
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "trunk"], check=True)
        write(test_file, "fn keeps_the_fill() {}\n")
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "the test, on trunk"], check=True)
        change({"src/c.rs": "// c2\n"}, "fix\n\nFailing-First: src/a_tests.rs::keeps_the_fill")
        expect("S7: a named test the change doesn't touch fails",
               any("does not touch src/a_tests.rs" in f for f in check_failing_first(root, "trunk", "fix-x")))
        change({test_file: "fn t() {}\n"},
               "fix\n\nFailing-First: coordinator-records/red/finding-1.log (t red at abc)")
        expect("S7: a line in the old free-text form fails",
               any("is not `Failing-First: <file>::<test name>`" in f
                   for f in check_failing_first(root, "trunk", "fix-x")))
        change({"tests/test_x.py": "class TestFill:\n    def test_kept(self): ...\n"},
               "fix\n\nFailing-First: tests/test_x.py::TestFill::test_kept[case-1]")
        expect("S7: a pytest id with its class and case holds",
               check_failing_first(root, "trunk", "fix-x") == [])

        listed = dict(cfg, write_paths=["src/w.py", "src/w.rs"])
        write("src/w.py", "async def f(q):\n    q.put_nowait(1)\n")
        expect("S11: a put_nowait on a write path with no comment fails",
               any("src/w.py:2: `put_nowait`" in f for f in check_write_paths(root, listed)))
        expect("S11: a module not listed is not a write path", check_write_paths(root, cfg) == [])
        write("src/w.py", "async def f(q):\n    q.put_nowait(1)  # S11: counted in drops; re-sent by the poll\n")
        expect("S11: the comment on its line holds", check_write_paths(root, listed) == [])
        write("src/w.py", "async def f(q):\n    # S11: counted in drops; re-sent by the poll\n    q.put_nowait(\n        1)\n")
        expect("S11: the comment above its statement holds", check_write_paths(root, listed) == [])
        write("src/w.py", "def f(lock):\n    # S11: counted\n    if lock.locked() or lock.acquire(blocking=False):\n        pass\n")
        found = check_write_paths(root, listed)
        expect("S11: a comment not in S11's form does not hold", any("src/w.py:3" in f for f in found))
        write("src/w.py", "# put_nowait( is said here only\n")
        expect("S11: a token in a comment is not a call", check_write_paths(root, listed) == [])
        write("src/w.rs", "fn f() { let _ = tx.try_send(x); }\n")
        expect("S11: a try_send on a write path with no comment fails",
               any("src/w.rs:1: `try_send`" in f for f in check_write_paths(root, listed)))
        write("src/w.rs", "// S11: counted by bus_dropped; re-sent by the subscriber's resync\n"
                          "fn f() { let _ = tx.try_send(x); }\n")
        expect("S11: a Rust comment above holds", check_write_paths(root, listed) == [])
        write("tools/code-structure.toml", 'write_paths = ["src/w.py", "src/w.rs"]\n')
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "list them"], check=True)
        write("tools/code-structure.toml", 'write_paths = ["src/w.rs"]\n')
        subprocess.run(["git", *env, "-C", str(root), "commit", "-qm", "drop one"], check=True)
        no_py = dict(cfg, write_paths=["src/w.rs"])
        expect("S11: a write path removed with no trailer naming it fails",
               any("no longer lists src/w.py" in f for f in check_baselines(root, no_py, "HEAD~1")))
        subprocess.run(["git", *env, "-C", str(root), "commit", "-q", "--amend", "-m",
                        "drop one\n\nBaseline-Change: src/w.py writes nothing now"], check=True)
        expect("S11: a write path removed with its trailer holds",
               not any("no longer lists" in f for f in check_baselines(root, no_py, "HEAD~1")))

    for name in failed:
        print(f"FAIL  {name}", file=sys.stderr)
    if failed:
        print(f"code-structure self-test FAILED: {len(failed)} of {cases}", file=sys.stderr)
        return 1
    print(f"code-structure self-test OK: {cases} cases, each check red on its planted violation")
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["--self-test"]:
        return self_test()
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    cfg = tomllib.loads((root / "tools" / "code-structure.toml").read_text(encoding="utf-8"))
    command = argv[0]
    if command == "interims":
        found = check_interims(root, cfg, write="--write" in argv)
    elif command == "pins":
        found = check_pins(root, cfg)
    elif command == "shellouts":
        found = check_shellouts(root, cfg)
    elif command == "size":
        if "--base" not in argv:
            return 2
        found, notes = check_size(root, cfg, argv[argv.index("--base") + 1])
        for note in notes:
            print(note)
    elif command == "failing-first":
        if "--base" not in argv:
            return 2
        found = check_failing_first(root, argv[argv.index("--base") + 1], branch_of(root))
    elif command == "licences":
        found = check_licences(root, cfg)
    elif command == "write-paths":
        found = check_write_paths(root, cfg)
    elif command == "baselines":
        if "--base" not in argv:
            return 2
        found = check_baselines(root, cfg, argv[argv.index("--base") + 1])
    else:
        print(f"code-structure: no check {command!r}", file=sys.stderr)
        return 2
    for finding in found:
        print(finding, file=sys.stderr)
    if found:
        print(f"check-{command} FAILED: {len(found)} finding(s)", file=sys.stderr)
        return 1
    print(f"check-{command} OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
