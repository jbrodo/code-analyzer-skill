#!/usr/bin/env python3
"""Rank the files of a codebase by technical-debt "interest": how often they
change (git churn) times how hard they are to change (size and a branching
complexity proxy), plus the debt markers they carry (TODO/FIXME/HACK, lint
suppressions, deprecations).

Standard library only, read-only: it reads files as text and runs only
`git log` / `git rev-parse`. Complexity is a language-agnostic proxy (count of
branching keywords and boolean operators), not a compiler metric: confirm the
top files with the project's own tools (lizard, radon, eslint, PMD...).

Usage:
    python3 debt_hotspots.py [PATH] [--since "12 months ago"] [--top N]
                             [--json] [--max-files N] [--exclude GLOB ...]

Score = churn_rank x complexity_rank (both percentiles in 0..1), so a file
ranks high only when it is both complex and frequently changed. Files that
are complex but never change are listed separately as "cold debt": they cost
little interest today and rarely deserve refactoring first.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import TypedDict

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build", "out",
    "target", "bin", "obj", ".venv", "venv", "env", "__pycache__", ".tox",
    ".mypy_cache", ".pytest_cache", ".gradle", ".idea", ".vscode", "Pods",
    ".next", ".nuxt", "coverage", ".terraform", "third_party", "deps",
}

SOURCE_EXTS = {
    ".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts", ".vue",
    ".svelte", ".java", ".kt", ".kts", ".scala", ".groovy", ".cs", ".fs", ".vb",
    ".go", ".rs", ".php", ".rb", ".swift", ".m", ".mm", ".c", ".h", ".cc", ".cpp",
    ".cxx", ".hpp", ".hh", ".hxx", ".dart", ".ex", ".exs", ".erl", ".hs", ".clj",
    ".lua", ".pl", ".pm", ".r", ".jl", ".sh", ".bash", ".ps1", ".sql", ".sol",
    ".cob", ".cbl", ".abap", ".tf", ".zig", ".nim", ".ml",
}

BRANCH_RE = re.compile(
    r"\b(?:if|elif|elsif|else\s+if|for|foreach|while|until|case|when|catch|except|"
    r"rescue|guard|unless|match)\b|&&|\|\||\?\?|\band\b|\bor\b|\?(?=[^:?.\]]*:)"
)
MARKER_RES = {
    "todo": re.compile(r"\b(?:TODO|FIXME|HACK|XXX|KLUDGE|WORKAROUND)\b"),
    "suppression": re.compile(
        r"noqa|type:\s*ignore|pylint:\s*disable|eslint-disable|@ts-ignore|@ts-expect-error|"
        r"@SuppressWarnings|#pragma\s+warning\s+disable|SuppressMessage|//\s*nolint|"
        r"#\[allow\(|rubocop:disable|phpstan-ignore|@phpstan-ignore|swiftlint:disable|"
        r"NOSONAR|shellcheck\s+disable"
    ),
    "deprecated": re.compile(r"@deprecated|@Deprecated|\[Obsolete|#\[deprecated|DeprecationWarning|\bdeprecated\b", re.I),
}
TEST_RE = re.compile(r"(^|/)(tests?|spec|__tests__|testdata|fixtures?)(/|$)|(_test|\.test|\.spec|Test|Tests|_spec)\.[^/]+$")


def git(root: Path, *args: str) -> str | None:
    try:
        res = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                             text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return res.stdout if res.returncode == 0 else None


def walk(root: Path, max_files: int, excludes: list[str]) -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.suffix.lower() not in SOURCE_EXTS:
                continue
            rel = p.relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, g) for g in excludes):
                continue
            files.append(p)
            if len(files) >= max_files:
                return files
    return files


def measure(path: Path) -> dict[str, int]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"loc": 0, "branches": 0, "todo": 0, "suppression": 0, "deprecated": 0}
    loc = branches = 0
    counts = {k: 0 for k in MARKER_RES}
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        loc += 1
        for k, rx in MARKER_RES.items():
            if rx.search(s):
                counts[k] += 1
        if s.startswith(("#", "//", "/*", "*", "--")):
            continue
        branches += len(BRANCH_RE.findall(s))
    return {"loc": loc, "branches": branches, **counts}


def churn(root: Path, since: str) -> tuple[dict[str, dict], str]:
    """Commits, changed lines and authors per path (relative to root)."""
    top = git(root, "rev-parse", "--show-toplevel")
    if top is None:
        return {}, "unavailable"
    prefix = os.path.relpath(root.resolve(), Path(top.strip()).resolve())
    prefix = "" if prefix == "." else prefix.replace(os.sep, "/") + "/"
    out = git(root, "log", f"--since={since}", "--no-merges", "--no-renames",
              "--numstat", "--format=@@%ae", "--", ".")
    if out is None:
        return {}, "unavailable"
    data: dict[str, dict] = defaultdict(lambda: {"commits": 0, "lines": 0, "authors": set()})
    author = ""
    for line in out.splitlines():
        if line.startswith("@@"):
            author = line[2:]
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        added, deleted, path = parts
        if not path.startswith(prefix):
            continue
        d = data[path[len(prefix):]]
        d["commits"] += 1
        d["lines"] += (int(added) if added.isdigit() else 0) + (int(deleted) if deleted.isdigit() else 0)
        d["authors"].add(author)
    shallow = git(root, "rev-parse", "--is-shallow-repository")
    return data, "complete" if shallow and shallow.strip() == "false" else "partial"


def percentile_ranks(values: list[float]) -> list[float]:
    """Rank in 0..1; ties share the same rank; zeros stay 0."""
    ordered = sorted(set(v for v in values if v > 0))
    if not ordered:
        return [0.0] * len(values)
    pos = {v: (i + 1) / len(ordered) for i, v in enumerate(ordered)}
    return [pos.get(v, 0.0) for v in values]


class DebtRow(TypedDict):
    path: str
    test: bool
    loc: int
    branches: int
    todo: int
    suppression: int
    deprecated: int
    commits: int
    churned_lines: int
    authors: int
    churn_rank: float
    complexity_rank: float
    score: float


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--since", default="12 months ago", help="git log window (default: 12 months ago)")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-files", type=int, default=20000)
    ap.add_argument("--exclude", action="append", default=[], help="glob on the relative path; repeatable")
    args = ap.parse_args()

    root = Path(args.path)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2

    files = walk(root, args.max_files, args.exclude)
    history, status = churn(root, args.since)
    is_git = status != "unavailable"
    rows: list[DebtRow] = []
    for f in files:
        rel = f.relative_to(root).as_posix()
        m = measure(f)
        h = history.get(rel, {"commits": 0, "lines": 0, "authors": set()})
        rows.append({
            "path": rel, "test": bool(TEST_RE.search(rel)),
            "loc": m["loc"], "branches": m["branches"], "todo": m["todo"],
            "suppression": m["suppression"], "deprecated": m["deprecated"],
            "churn_rank": 0.0, "complexity_rank": 0.0, "score": 0.0,
            "commits": h["commits"], "churned_lines": h["lines"], "authors": len(h["authors"]),
        })

    complexity = [r["branches"] + r["loc"] / 25 for r in rows]
    c_rank = percentile_ranks(complexity)
    h_rank = percentile_ranks([float(r["commits"]) for r in rows])
    for r, c, h in zip(rows, c_rank, h_rank):
        r["complexity_rank"] = round(c, 3)
        r["churn_rank"] = round(h, 3)
        r["score"] = round(c * h, 3)

    prod = [r for r in rows if not r["test"]]
    hot = sorted((r for r in prod if r["score"] > 0), key=lambda r: (-r["score"], -r["branches"]))[: args.top]
    cold = sorted((r for r in prod if status == "complete" and r["commits"] == 0 and r["complexity_rank"] >= 0.8),
                  key=lambda r: -r["branches"])[: args.top]
    markers = sorted((r for r in rows if r["todo"] + r["suppression"] + r["deprecated"]),
                     key=lambda r: -(r["todo"] + r["suppression"] + r["deprecated"]))[: args.top]
    totals = {k: sum(r[k] for r in rows) for k in ("loc", "todo", "suppression", "deprecated")}
    summary = {
        "root": str(root), "files": len(rows), "test_files": sum(r["test"] for r in rows),
        "git_history": is_git, "history_status": status, "since": args.since if is_git else None,
        "files_changed_in_window": sum(1 for r in rows if r["commits"]), **totals,
    }

    if args.json:
        json.dump({"summary": summary, "hotspots": hot, "cold_debt": cold, "markers": markers,
                   "files": rows}, sys.stdout, indent=2)
        print()
        return 0

    print(f"# Debt hotspots: {root}")
    print(f"files: {summary['files']} ({summary['test_files']} test) · loc: {totals['loc']} · "
          f"TODO/FIXME: {totals['todo']} · suppressions: {totals['suppression']} · deprecations: {totals['deprecated']}")
    if not is_git:
        print("Git history unavailable: churn unknown, rankings omitted")
    else:
        print(f"history: since {args.since}, {summary['files_changed_in_window']} source files changed")
    if status == "partial":
        print("Partial history: observed churn is a lower bound, cold debt omitted")
    print("\n## Hotspots (complex AND frequently changed; refactor these first)")
    if hot:
        print(f"{'score':>5} {'commits':>7} {'authors':>7} {'loc':>6} {'branches':>8}  path")
        for r in hot:
            print(f"{r['score']:>5.2f} {r['commits']:>7} {r['authors']:>7} {r['loc']:>6} {r['branches']:>8}  {r['path']}")
    else:
        print("none")
    print("\n## Cold debt (complex but unchanged in the window; low interest)" if status == "complete"
          else "\n## Most complex files (check churn by hand before ranking)")
    candidates = cold if status == "complete" else sorted(prod, key=lambda r: -r["branches"])[:args.top]
    for r in candidates:
        print(f"  {r['loc']:>6} loc {r['branches']:>5} branches  {r['path']}")
    if not candidates:
        print("none")
    print("\n## Debt markers (TODO/FIXME, suppressions, deprecations)")
    for r in markers:
        print(f"  todo={r['todo']:<3} suppress={r['suppression']:<3} deprecated={r['deprecated']:<3} {r['path']}")
    if not markers:
        print("none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
