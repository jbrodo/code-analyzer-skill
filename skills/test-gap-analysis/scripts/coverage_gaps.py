#!/usr/bin/env python3
"""Read a coverage report in any common format and list the untested code:
uncovered line ranges and partially covered branches per file, ranked by how
much is missing. Optionally restrict to the lines changed since a git ref
(diff coverage), list source files that never appear in the report, compare
with an earlier run, and fail under a threshold.

Standard library only; reads the report and, with --diff, runs a read-only
`git diff`. It never runs the tests: produce the report with the project's
own coverage command first (see references/coverage-tools.md).

Formats (auto-detected): LCOV (`lcov.info`), Cobertura XML (`coverage.xml`,
`cobertura.xml`), JaCoCo XML (`jacoco.xml`), Clover XML (`clover.xml`),
Go coverprofile (`cover.out`), coverage.py JSON (`coverage json`), Istanbul
`coverage-final.json`, SimpleCov `.resultset.json`.

Usage:
    python3 coverage_gaps.py REPORT [REPORT ...] [--root DIR] [--diff REF]
                             [--source DIR] [--exclude GLOB ...]
                             [--compare OLD.json] [--fail-under PCT]
                             [--top N] [--json]

--diff REF       only changed lines since REF (e.g. origin/main); the
                 percentage and --fail-under then use diff coverage.
                 Missing changed source files are checked under --source
                 (default: repository root). Zero measured lines yield N/A.
--fail-under PCT exit 1 below threshold, 2 for incomplete data or errors.
                 A diff with no applicable lines and no missing files exits 0.
--source DIR     also list source files under DIR that have no coverage data
                 at all (never loaded by the tests), skipping test files.
--compare FILE   an earlier --json output: print the coverage delta and the
                 lines newly covered, to verify that new tests hit their target.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import TypedDict

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build", "out",
    "target", "bin", "obj", ".venv", "venv", "env", "__pycache__", ".tox",
    ".mypy_cache", ".pytest_cache", ".gradle", ".idea", ".vscode", "Pods",
    ".next", ".nuxt", "coverage", "htmlcov", ".terraform", "third_party", "deps",
}
SOURCE_EXTS = {
    ".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts", ".vue",
    ".svelte", ".java", ".kt", ".kts", ".scala", ".cs", ".fs", ".vb", ".go",
    ".rs", ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".php", ".rb", ".swift",
    ".dart", ".ex", ".exs",
}
TEST_FILE_RE = re.compile(
    r"(^test_.*|.*_test\.\w+$|.*_tests?\.py$|.*\.(test|spec)\.\w+$|.*Tests?\.(java|kt|cs|swift|scala)$"
    r"|.*_spec\.rb$|.*Spec\.(kt|scala|groovy)$|conftest\.py$)"
)
TEST_DIRS = {"test", "tests", "spec", "specs", "__tests__", "testing", "androidTest", "testFixtures"}


class FileCov:
    """Per-file coverage: line -> hits, and line -> (covered branches, total branches)."""

    def __init__(self) -> None:
        self.lines: dict[int, int] = {}
        self.branches: dict[int, list[int]] = {}

    def add_line(self, line: int, hits: int) -> None:
        if line > 0:
            self.lines[line] = max(self.lines.get(line, 0), hits)

    def add_branch(self, line: int, covered: int, total: int) -> None:
        if line > 0 and total > 0:
            cur = self.branches.get(line)
            if cur is None or (cur[1] == total and covered > cur[0]):
                self.branches[line] = [covered, total]
            elif cur[1] != total:
                self.branches[line] = [cur[0] + covered, cur[1] + total]


# ---------------------------------------------------------------- parsers

def parse_lcov(text: str, cov: dict[str, FileCov]) -> None:
    cur: FileCov | None = None
    branch_hits: dict[int, list[int]] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("SF:"):
            cur = cov.setdefault(line[3:], FileCov())
            branch_hits = {}
        elif cur is None:
            continue
        elif line.startswith("DA:"):
            parts = line[3:].split(",")
            if len(parts) >= 2 and parts[0].isdigit():
                cur.add_line(int(parts[0]), _int(parts[1]))
        elif line.startswith("BRDA:"):
            parts = line[5:].split(",")
            if len(parts) >= 4 and parts[0].isdigit():
                b = branch_hits.setdefault(int(parts[0]), [0, 0])
                b[1] += 1
                if parts[3] not in ("-", "0"):
                    b[0] += 1
        elif line == "end_of_record":
            for ln, (c, t) in branch_hits.items():
                cur.branches[ln] = [c, t]
            cur, branch_hits = None, {}


def parse_go(text: str, cov: dict[str, FileCov]) -> None:
    # file:startLine.startCol,endLine.endCol numStmts count
    rx = re.compile(r"^(.+):(\d+)\.\d+,(\d+)\.\d+\s+\d+\s+(\d+)$")
    for raw in text.splitlines():
        m = rx.match(raw.strip())
        if not m:
            continue
        fc = cov.setdefault(m.group(1), FileCov())
        start, end, count = int(m.group(2)), int(m.group(3)), int(m.group(4))
        for ln in range(start, end + 1):
            fc.add_line(ln, count)


def parse_cobertura(root: ET.Element, cov: dict[str, FileCov]) -> None:
    sources = [s.text.strip() for s in root.iter("source") if s.text and s.text.strip()]
    for cls in root.iter("class"):
        fname = cls.get("filename")
        if not fname:
            continue
        fname = _join_source(fname, sources)
        fc = cov.setdefault(fname, FileCov())
        lines_el = cls.find("lines")
        for ln in (lines_el if lines_el is not None else []):
            if ln.tag != "line":
                continue
            num = _int(ln.get("number"))
            fc.add_line(num, _int(ln.get("hits")))
            cc = ln.get("condition-coverage")
            if ln.get("branch") == "true" and cc:
                m = re.search(r"\((\d+)/(\d+)\)", cc)
                if m:
                    fc.add_branch(num, int(m.group(1)), int(m.group(2)))


def parse_jacoco(root: ET.Element, cov: dict[str, FileCov]) -> None:
    for pkg in root.iter("package"):
        pname = pkg.get("name", "")
        for sf in pkg.findall("sourcefile"):
            fname = f"{pname}/{sf.get('name')}" if pname else sf.get("name", "")
            fc = cov.setdefault(fname, FileCov())
            for ln in sf.findall("line"):
                num = _int(ln.get("nr"))
                fc.add_line(num, _int(ln.get("ci")))
                mb, cb = _int(ln.get("mb")), _int(ln.get("cb"))
                if mb + cb:
                    fc.add_branch(num, cb, mb + cb)


def parse_clover(root: ET.Element, cov: dict[str, FileCov]) -> None:
    for f in root.iter("file"):
        fname = f.get("path") or f.get("name")
        if not fname:
            continue
        fc = cov.setdefault(fname, FileCov())
        for ln in f.findall("line"):
            num = _int(ln.get("num"))
            if ln.get("type") == "method":
                continue
            if ln.get("type") == "cond":
                t, c = _int(ln.get("truecount")), _int(ln.get("falsecount"))
                fc.add_branch(num, int(t > 0) + int(c > 0), 2)
                fc.add_line(num, t + c)
            else:
                fc.add_line(num, _int(ln.get("count")))


def parse_coverage_py(data: dict, cov: dict[str, FileCov]) -> None:
    for fname, info in data.get("files", {}).items():
        fc = cov.setdefault(fname, FileCov())
        for ln in info.get("executed_lines", []):
            fc.add_line(ln, 1)
        for ln in info.get("missing_lines", []):
            fc.add_line(ln, 0)
        missing = defaultdict(int)
        for src, _dst in info.get("missing_branches", []):
            missing[src] += 1
        executed = defaultdict(int)
        for src, _dst in info.get("executed_branches", []):
            executed[src] += 1
        for ln in set(missing) | set(executed):
            fc.add_branch(ln, executed[ln], executed[ln] + missing[ln])


def parse_istanbul(data: dict, cov: dict[str, FileCov]) -> None:
    for key, info in data.items():
        if not isinstance(info, dict) or "statementMap" not in info:
            continue
        fc = cov.setdefault(info.get("path", key), FileCov())
        for sid, loc in info["statementMap"].items():
            hits = _int(info.get("s", {}).get(sid))
            for ln in range(loc["start"]["line"], (loc.get("end") or loc["start"])["line"] + 1):
                fc.add_line(ln, hits)
        for bid, br in info.get("branchMap", {}).items():
            counts = info.get("b", {}).get(bid, [])
            line = (br.get("loc") or br.get("locations", [{}])[0]).get("start", {}).get("line", 0)
            if counts:
                fc.add_branch(line, sum(1 for c in counts if c), len(counts))


def parse_simplecov(data: dict, cov: dict[str, FileCov]) -> None:
    for run in data.values():
        files = run.get("coverage", {}) if isinstance(run, dict) else {}
        for fname, info in files.items():
            lines = info.get("lines", []) if isinstance(info, dict) else info
            fc = cov.setdefault(fname, FileCov())
            for i, hits in enumerate(lines, start=1):
                if hits is not None and hits != "ignored":
                    fc.add_line(i, _int(hits))
            branches = info.get("branches", {}) if isinstance(info, dict) else {}
            per_line: dict[int, list[int]] = {}
            for cond, targets in branches.items():
                # key: "[:if, id, start_line, start_col, end_line, end_col]"
                nums = re.findall(r"-?\d+", cond)
                if len(nums) < 2 or not isinstance(targets, dict):
                    continue
                b = per_line.setdefault(int(nums[1]), [0, 0])
                for hits in targets.values():
                    b[1] += 1
                    b[0] += int(bool(hits))
            for ln, (c, t) in per_line.items():
                fc.add_branch(ln, c, t)


def load_report(path: Path, cov: dict[str, FileCov]) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    head = text.lstrip()[:2000]
    if head.startswith("<"):
        root = ET.fromstring(text)
        if root.tag == "report" and root.find(".//sourcefile") is not None:
            parse_jacoco(root, cov)
            return "jacoco"
        if root.tag == "coverage" and root.find(".//class") is not None:
            parse_cobertura(root, cov)
            return "cobertura"
        if root.tag == "coverage" and root.find(".//file") is not None:
            parse_clover(root, cov)
            return "clover"
        if root.tag == "coverage":
            return "cobertura"
        raise ValueError(f"{path}: unknown XML coverage format <{root.tag}>")
    if head.startswith("{"):
        data = json.loads(text)
        if isinstance(data.get("files"), dict) and "meta" in data:
            parse_coverage_py(data, cov)
            return "coverage.py"
        if any(isinstance(v, dict) and "statementMap" in v for v in data.values()):
            parse_istanbul(data, cov)
            return "istanbul"
        if any(isinstance(v, dict) and "coverage" in v for v in data.values()):
            parse_simplecov(data, cov)
            return "simplecov"
        raise ValueError(f"{path}: unknown JSON coverage format")
    if head.startswith("mode:"):
        parse_go(text, cov)
        return "go"
    if re.search(r"^(TN|SF):", text, re.M):
        parse_lcov(text, cov)
        return "lcov"
    raise ValueError(f"{path}: unknown coverage format")


# ---------------------------------------------------------------- helpers

def _int(v) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def _join_source(fname: str, sources: list[str]) -> str:
    if os.path.isabs(fname) or not sources:
        return fname
    for s in sources:
        cand = os.path.join(s, fname)
        if os.path.exists(cand):
            return cand
    return os.path.join(sources[0], fname) if os.path.isabs(sources[0]) else fname


def normalise(cov: dict[str, FileCov], root: Path) -> dict[str, FileCov]:
    """Make paths relative to root where possible; resolve package-relative
    paths (JaCoCo, Go module paths) by suffix against files under root."""
    index: dict[str, list[str]] = defaultdict(list)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            if os.path.splitext(f)[1] in SOURCE_EXTS:
                rel = os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, "/")
                index[f].append(rel)
    out: dict[str, FileCov] = {}
    for name, fc in cov.items():
        rel = _relativise(name, root, index)
        if rel in out:  # same file reported twice (e.g. two reports): merge
            for ln, h in fc.lines.items():
                out[rel].add_line(ln, h)
            for ln, (c, t) in fc.branches.items():
                out[rel].add_branch(ln, c, t)
        else:
            out[rel] = fc
    return out


def _relativise(name: str, root: Path, index: dict[str, list[str]]) -> str:
    p = name.replace("\\", "/")
    if p.startswith("file://"):
        p = p[7:]
    if os.path.isabs(p):
        try:
            return Path(p).resolve().relative_to(root).as_posix()
        except ValueError:
            pass
    elif (root / p).exists():
        return Path(os.path.normpath(p)).as_posix()
    # match by the longest common trailing path (reports made on another machine,
    # package-relative paths): unique best match with >= 2 segments, or a unique basename
    segs = [s for s in p.split("/") if s not in ("", ".")]
    scored = []
    for c in index.get(os.path.basename(p), []):
        cs = c.split("/")
        n = 0
        while n < min(len(cs), len(segs)) and cs[-1 - n] == segs[-1 - n]:
            n += 1
        scored.append((n, c))
    if scored:
        best = max(n for n, _ in scored)
        top = [c for n, c in scored if n == best]
        if len(top) == 1 and (best >= 2 or len(scored) == 1):
            return top[0]
    # Go module paths: drop leading segments until the rest exists
    parts = p.strip("/").split("/")
    for i in range(1, len(parts)):
        rest = "/".join(parts[i:])
        if (root / rest).exists():
            return rest
    return p


def ranges(nums: list[int]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for n in sorted(nums):
        if out and n == out[-1][1] + 1:
            out[-1] = (out[-1][0], n)
        else:
            out.append((n, n))
    return out


def fmt_ranges(rs: list[tuple[int, int]], limit: int = 12) -> str:
    parts = [f"{a}" if a == b else f"{a}-{b}" for a, b in rs[:limit]]
    if len(rs) > limit:
        parts.append(f"... (+{len(rs) - limit} ranges)")
    return ", ".join(parts)


def git_changed_lines(root: Path, ref: str) -> dict[str, set[int]]:
    top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True, check=True).stdout.strip()
    diff = subprocess.run(["git", "-C", str(root), "diff", "--no-color", "--no-ext-diff",
                           "-U0", "--relative", ref, "--"],
                          capture_output=True, text=True, check=True, cwd=top).stdout
    changed: dict[str, set[int]] = defaultdict(set)
    cur = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            cur = None if line[4:] == "/dev/null" else line[4:].removeprefix("b/")
        elif line.startswith("@@") and cur:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if m:
                start, count = int(m.group(1)), int(m.group(2) or 1)
                changed[cur].update(range(start, start + count))
    return changed


def is_test_path(rel: str) -> bool:
    parts = rel.split("/")
    return bool(TEST_FILE_RE.match(parts[-1])) or any(p in TEST_DIRS for p in parts[:-1])


def find_unreported(source: Path, root: Path, reported: set[str], excludes: list[str]) -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(source):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for f in filenames:
            if os.path.splitext(f)[1] not in SOURCE_EXTS:
                continue
            rel = os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, "/")
            if rel in reported or is_test_path(rel) or _excluded(rel, excludes):
                continue
            if f in ("__init__.py",) and os.path.getsize(os.path.join(dirpath, f)) == 0:
                continue
            out.append(rel)
    return sorted(out)


def _excluded(rel: str, excludes: list[str]) -> bool:
    return any(fnmatch.fnmatch(rel, g) for g in excludes)


# ---------------------------------------------------------------- analysis

class FileReport(TypedDict):
    file: str
    lines: int
    covered: int
    line_pct: float
    branches: int
    branches_covered: int
    uncovered_ranges: list[tuple[int, int]]
    partial_branches: list[dict[str, int]]
    covered_lines: list[int]


def analyse(cov: dict[str, FileCov], changed: dict[str, set[int]] | None, excludes: list[str]) -> dict:
    files: list[FileReport] = []
    tot_lines = tot_cov = tot_br = tot_br_cov = 0
    for name, fc in sorted(cov.items()):
        if _excluded(name, excludes):
            continue
        scope = None
        if changed is not None:
            scope = changed.get(name)
            if not scope:
                continue
        lines = {ln: h for ln, h in fc.lines.items() if scope is None or ln in scope}
        branches = {ln: b for ln, b in fc.branches.items() if scope is None or ln in scope}
        if not lines and not branches:
            continue
        uncovered = [ln for ln, h in lines.items() if h == 0]
        partial = sorted((ln, c, t) for ln, (c, t) in branches.items() if c < t and lines.get(ln, 1) > 0)
        n_cov = len(lines) - len(uncovered)
        br_t = sum(t for _c, t in branches.values())
        br_c = sum(c for c, _t in branches.values())
        tot_lines += len(lines)
        tot_cov += n_cov
        tot_br += br_t
        tot_br_cov += br_c
        files.append({
            "file": name,
            "lines": len(lines),
            "covered": n_cov,
            "line_pct": round(100.0 * n_cov / len(lines), 1) if lines else 100.0,
            "branches": br_t,
            "branches_covered": br_c,
            "uncovered_ranges": ranges(uncovered),
            "partial_branches": [{"line": ln, "covered": c, "total": t} for ln, c, t in partial],
            "covered_lines": sorted(ln for ln, h in lines.items() if h > 0),
        })
    files.sort(key=lambda f: (-(f["lines"] - f["covered"]), -len(f["partial_branches"]), f["file"]))
    return {
        "mode": "diff" if changed is not None else "full",
        "total": {
            "lines": tot_lines,
            "covered": tot_cov,
            "line_pct": round(100.0 * tot_cov / tot_lines, 1) if tot_lines else None,
            "branches": tot_br,
            "branches_covered": tot_br_cov,
            "branch_pct": round(100.0 * tot_br_cov / tot_br, 1) if tot_br else None,
        },
        "files": files,
    }


def compare(old: dict, new: dict) -> dict:
    old_files = {f["file"]: f for f in old.get("files", [])}
    gained = []
    for f in new["files"]:
        before = old_files.get(f["file"])
        prev = set(before.get("covered_lines", [])) if before else set()
        newly = sorted(set(f["covered_lines"]) - prev)
        if newly or (before and before["line_pct"] != f["line_pct"]):
            gained.append({"file": f["file"], "before_pct": before["line_pct"] if before else None,
                           "after_pct": f["line_pct"], "newly_covered": ranges(newly)})
    return {"before_pct": old.get("total", {}).get("line_pct"), "after_pct": new["total"]["line_pct"],
            "files": gained}


def print_report(res: dict, formats: list[str], unreported: list[str], delta: dict | None, top: int) -> None:
    t = res["total"]
    label = "Diff coverage (changed lines only)" if res["mode"] == "diff" else "Coverage"
    br = f", branches {t['branch_pct']}% ({t['branches_covered']}/{t['branches']})" if t["branch_pct"] is not None else ""
    pct = f"{t['line_pct']}%" if t["line_pct"] is not None else "N/A"
    print(f"## {label}\nformat: {', '.join(formats)} · lines {pct} ({t['covered']}/{t['lines']}){br}\n")
    gaps = [f for f in res["files"] if f["uncovered_ranges"] or f["partial_branches"]]
    print(f"## Files with untested code ({len(gaps)} of {len(res['files'])}, most missing lines first)")
    if not gaps:
        print("none")
    for f in gaps[:top]:
        missing = f["lines"] - f["covered"]
        print(f"- {f['file']}: {f['line_pct']}% ({missing} uncovered lines)")
        if f["uncovered_ranges"]:
            print(f"    uncovered lines: {fmt_ranges([tuple(r) for r in f['uncovered_ranges']])}")
        if f["partial_branches"]:
            pb = ", ".join(f"{b['line']} ({b['covered']}/{b['total']})" for b in f["partial_branches"][:12])
            more = f" ... (+{len(f['partial_branches']) - 12})" if len(f["partial_branches"]) > 12 else ""
            print(f"    partial branches: {pb}{more}")
    if len(gaps) > top:
        print(f"... {len(gaps) - top} more files (use --top or --json)")
    if unreported:
        print(f"\n## Source files with no coverage data ({len(unreported)}): never loaded by the tests, or excluded from measurement")
        for u in unreported[:top]:
            print(f"- {u}")
        if len(unreported) > top:
            print(f"... {len(unreported) - top} more")
    if delta:
        before, after = (f"{v}%" if v is not None else "N/A" for v in (delta["before_pct"], delta["after_pct"]))
        print(f"\n## Change since the earlier run\nlines {before} -> {after}")
        for f in delta["files"][:top]:
            nc = fmt_ranges([tuple(r) for r in f["newly_covered"]]) or "none"
            print(f"- {f['file']}: {f['before_pct']}% -> {f['after_pct']}%; newly covered: {nc}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("reports", nargs="+", type=Path)
    ap.add_argument("--root", type=Path, default=Path("."), help="repository root (default: .)")
    ap.add_argument("--diff", metavar="REF", help="only lines changed since REF")
    ap.add_argument("--source", type=Path, help="list source files under DIR missing from the report")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    ap.add_argument("--compare", type=Path, metavar="OLD.json", help="earlier --json output to diff against")
    ap.add_argument("--fail-under", type=float, metavar="PCT")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = args.root.resolve()
    raw: dict[str, FileCov] = {}
    formats = []
    for rp in args.reports:
        try:
            formats.append(load_report(rp, raw))
        except (OSError, ValueError, ET.ParseError, json.JSONDecodeError) as e:
            print(f"cannot read {rp}: {e}", file=sys.stderr)
            return 2
    cov = normalise(raw, root)
    changed = None
    if args.diff:
        try:
            changed = git_changed_lines(root, args.diff)
        except (OSError, subprocess.CalledProcessError) as e:
            print(f"git diff {args.diff} failed: {getattr(e, 'stderr', e)}", file=sys.stderr)
            return 2
    res = analyse(cov, changed, args.exclude)
    unreported = []
    if args.source or changed is not None:
        source = args.source.resolve() if args.source else root
        if not source.is_dir():
            print(f"invalid source directory: {source}", file=sys.stderr)
            return 2
        unreported = find_unreported(source, root, set(cov), args.exclude)
        if changed is not None:
            unreported = [u for u in unreported if u in changed]
    delta = compare(json.loads(args.compare.read_text()), res) if args.compare else None

    if args.json:
        json.dump({"root": str(root), "formats": formats, **res, "unreported_files": unreported,
                   **({"compare": delta} if delta else {})}, sys.stdout, indent=2)
        print()
    else:
        print_report(res, formats, unreported, delta, args.top)
    if args.fail_under is None:
        return 0
    if unreported:
        print("Coverage incomplete: source files missing from report", file=sys.stderr)
        return 2
    if res["total"]["line_pct"] is None:
        if changed is not None:
            return 0
        print("Coverage incomplete: no measured lines", file=sys.stderr)
        return 2
    if res["total"]["line_pct"] < args.fail_under:
        print(f"\ncoverage {res['total']['line_pct']}% is below {args.fail_under}%", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
