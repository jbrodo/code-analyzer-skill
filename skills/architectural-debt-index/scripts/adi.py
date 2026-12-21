#!/usr/bin/env python3
"""Compute the Architectural Debt Index (ADI) of a codebase and link it to the
findings of the other skills.

Method: Roveda, Arcelli Fontana, Pigazzini, Zanoni, "Towards an Architectural
Debt Index", SEAA 2018 (doi:10.1109/SEAA.2018.00073). For every detected
architectural smell AS_k:

    ASIS(AS_k) = quantile(Severity(AS_k)) * quantile(PageRank(AS_k))
    ADI        = sum_k ASIS(AS_k) * w(AS_k) * History(AS_k) / W

w(AS_k) is the number of unique vertices in the smell's affected subgraph, W
the number of unique vertices affected by at least one smell, History 0.5 /
1 / 2 for a shrinking / stable / growing smell. Smells: Cyclic Dependency
(CD), Hub-Like Dependency (HL), Unstable Dependency (UD) and, from git
history, Implicit Cross-Package Dependency (ICPD, listed but not in the index
unless --icpd-in-index, as in the paper). See references/adi-method.md for
every deviation from the paper.

Standard library only, read-only: reads source files and `git log` /
`git archive` output, never executes project code, never writes inside PATH.

Usage:
    python3 adi.py [PATH] [--depth N] [--json]
                   [--previous PREV.json | --previous-rev REV]
                   [--findings [SKILL=]FILE ...] [--reference REF.json]
                   [--icpd | --icpd-in-index] [--since DATE]
                   [--fail-above X] [--fail-on-increase]
    python3 adi.py --build-reference OUT.json RUN.json [RUN.json ...]
"""
from __future__ import annotations

import argparse
import bisect
import io
import json
import math
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dependency_graph as dg  # noqa: E402  (shipped next to this script)

SMELL_NAMES = {
    "CD": "Cyclic dependency",
    "HL": "Hub-like dependency",
    "UD": "Unstable dependency",
    "ICPD": "Implicit cross-package dependency",
}
HISTORY_WEIGHT = {"decreasing": 0.5, "stable": 1.0, "new": 1.0, "single-version": 1.0, "increasing": 2.0}
SEVERITIES = ["critical", "high", "medium", "low", "info"]
# finding id prefix -> skill that emits it (the generic F prefix is shared)
PREFIX_SKILL = {
    "CS": "smell-and-security-check", "AS": "smell-and-security-check",
    "SI": "smell-and-security-check", "SH": "smell-and-security-check",
    "VD": "dependency-and-supply-chain-check", "SP": "dependency-and-supply-chain-check",
    "PI": "dependency-and-supply-chain-check", "DH": "dependency-and-supply-chain-check",
    "SC": "secrets-and-config-check", "IC": "secrets-and-config-check",
    "TD": "tech-debt-refactoring", "TG": "test-gap-analysis",
    "P": "performance-analysis", "R": "pr-review", "F": "code-analysis",
}
ID_HEADING = re.compile(r"^#{2,5}\s+([A-Z]{1,3}\d+)\b\s*[—–:-]?\s*(.*)$")
ID_ROW = re.compile(r"^\|\s*([A-Z]{1,3}\d+)\s*\|(.*)$")
LOCATION = re.compile(r"`([^`\s:]+\.[\w]+|[^`\s:]+/[^`\s:]*):(\d+)(?:-\d+)?`")
PATH_ONLY = re.compile(r"`([^`\s:]+/[^`\s:]+\.[\w]+|[^`\s:/]+\.[a-z]{1,5})`")
SEVERITY_RE = re.compile(r"\b(critical|high|medium|low|info)\b", re.I)
STATUS_RE = re.compile(r"\b(false[- ]positive|accepted)\b", re.I)


# --- quantiles -------------------------------------------------------------

def quantile(x: float, ref: list[float]) -> float:
    """Mid-distribution quantile of x in a sorted reference list, in [0, 1]."""
    if not ref:
        raise ValueError("empty quantile reference")
    lo, hi = bisect.bisect_left(ref, x), bisect.bisect_right(ref, x)
    return (lo + 0.5 * (hi - lo)) / len(ref)


def score_1_to_5(q: float) -> int:
    """Eq. 5 of the paper: quintiles of the reference ADI distribution, 5 = worst."""
    for score, upper in enumerate((0.2, 0.4, 0.6, 0.8), 1):
        if q <= upper:
            return score
    return 5


# --- graph -----------------------------------------------------------------

def load_graph(root: Path, depth: int | None, max_files: int) -> dict:
    g, n_files = dg.build(root, depth, max_files)
    nodes = sorted(set(g.module_files) | {a for a, _ in g.edges} | {b for _, b in g.edges})
    adj: dict[str, set[str]] = defaultdict(set)
    rev: dict[str, set[str]] = defaultdict(set)
    for a, b in g.edges:
        adj[a].add(b)
        rev[b].add(a)
    file_module = {f: m for m, fs in g.module_files.items() for f in fs}
    return {"g": g, "files": n_files, "nodes": nodes, "adj": adj, "rev": rev, "file_module": file_module}


def pagerank(nodes: list[str], adj: dict[str, set[str]], d: float = 0.85) -> dict[str, float]:
    """PageRank (Brin and Page, d = 0.85) on 'depends on' edges, scaled by N so
    the mean is 1 and values are comparable between projects of different size."""
    n = len(nodes)
    if not n:
        return {}
    pr = {v: 1.0 / n for v in nodes}
    for _ in range(200):
        dangling = sum(pr[v] for v in nodes if not adj.get(v))
        new = {v: (1 - d) / n + d * dangling / n for v in nodes}
        for v in nodes:
            out = adj.get(v)
            if out:
                share = d * pr[v] / len(out)
                for w in out:
                    new[w] += share
        delta = sum(abs(new[v] - pr[v]) for v in nodes)
        pr = new
        if delta < 1e-12:
            break
    return {v: round(pr[v] * n, 6) for v in nodes}


def instability(v: str, adj, rev) -> float | None:
    ca, ce = len(rev.get(v, ())), len(adj.get(v, ()))
    return ce / (ca + ce) if ca + ce else None


def median(values: list[int]) -> float:
    s = sorted(values)
    if not s:
        return 0.0
    mid = len(s) // 2
    return float(s[mid]) if len(s) % 2 else (s[mid - 1] + s[mid]) / 2


def detect(graph: dict, ud_ratio: float) -> list[dict]:
    g, nodes, adj, rev = graph["g"], graph["nodes"], graph["adj"], graph["rev"]
    smells: list[dict] = []

    for comp in dg.sccs(nodes, adj):
        members = set(comp)
        cycle = dg.shortest_cycle(comp, adj)
        cyc_edges = list(zip(cycle, cycle[1:]))
        min_occ = min(g.edges[e]["count"] for e in cyc_edges)
        internal = sorted(e for e in g.edges if e[0] in members and e[1] in members)
        smells.append({
            "type": "CD", "subject": comp[0], "vertices": comp, "core": comp,
            "raw_severity": len(comp) * min_occ,
            "severity_basis": f"{len(comp)} modules x min edge occurrences {min_occ}",
            "evidence": [{"from": a, "to": b, "where": g.edges[(a, b)]["where"], "count": g.edges[(a, b)]["count"]}
                         for a, b in internal],
            "cycle": cycle,
        })

    connected = [v for v in nodes if adj.get(v) or rev.get(v)]
    med_in = median([len(rev.get(v, ())) for v in connected])
    med_out = median([len(adj.get(v, ())) for v in connected])
    for v in connected:
        fi, fo = len(rev.get(v, ())), len(adj.get(v, ()))
        if fi > med_in and fo > med_out and abs(fi - fo) < (fi + fo) / 4:
            neigh = sorted(rev.get(v, set()) | adj.get(v, set()))
            smells.append({
                "type": "HL", "subject": v, "vertices": sorted({v, *neigh}), "core": [v],
                "raw_severity": fi + fo,
                "severity_basis": f"fan-in {fi} + fan-out {fo} (medians {med_in:g} / {med_out:g})",
                "evidence": [{"from": a, "to": b, "where": g.edges[(a, b)]["where"], "count": g.edges[(a, b)]["count"]}
                             for a, b in sorted(g.edges) if v in (a, b)][:12],
            })

    for v in nodes:
        out = sorted(adj.get(v, ()))
        iv = instability(v, adj, rev)
        if not out or iv is None:
            continue
        less = {w: value for w in out if (value := instability(w, adj, rev)) is not None and value > iv}
        if less and len(less) / len(out) > ud_ratio:
            smells.append({
                "type": "UD", "subject": v, "vertices": sorted({v, *less}), "core": [v],
                "raw_severity": len(less),
                "severity_basis": f"{len(less)} of {len(out)} dependencies less stable than I={iv:.2f}",
                "evidence": [{"from": v, "to": w, "where": g.edges[(v, w)]["where"], "count": g.edges[(v, w)]["count"],
                              "I_to": round(less[w], 2)} for w in less],
            })
    return smells


def git(root: Path, *args: str, binary: bool = False):
    p = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode(errors="replace").strip() or f"git {args[0]} failed")
    return p.stdout if binary else p.stdout.decode(errors="replace")


def detect_icpd(root: Path, graph: dict, since: str | None, min_support: int,
                min_confidence: float, max_commit_files: int) -> tuple[list[dict], str | None]:
    """Files in different modules that change together, with no import edge
    between the two modules in either direction."""
    try:
        args = ["log", "--no-merges", "--relative", "--format=%x00", "--name-only"]
        if since:
            args.append(f"--since={since}")
        log = git(root, *args, "--", ".")
        if git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
            note = "shallow clone: co-change history is incomplete"
        else:
            note = None
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        return [], f"ICPD not computed: {e}"
    fm, edges = graph["file_module"], graph["g"].edges
    changes, pairs = Counter(), Counter()
    for chunk in log.split("\x00"):
        files = sorted({f for f in chunk.split("\n") if f in fm})
        if not files or len(files) > max_commit_files:
            continue
        changes.update(files)
        for a, b in combinations(files, 2):
            if fm[a] != fm[b]:
                pairs[(a, b)] += 1
    smells: list[dict] = []
    for (a, b), n in pairs.items():
        ma, mb = fm[a], fm[b]
        conf = n / min(changes[a], changes[b])
        if n >= min_support and conf >= min_confidence and (ma, mb) not in edges and (mb, ma) not in edges:
            smells.append({
                "type": "ICPD", "subject": a, "vertices": [a, b], "modules": sorted({ma, mb}), "core": sorted({ma, mb}),
                "raw_severity": n,
                "severity_basis": f"{n} common commits, confidence {conf:.2f}, no import between {ma} and {mb}",
                "evidence": [{"from": a, "to": b, "co_changes": n, "confidence": round(conf, 2)}],
            })
    smells.sort(key=lambda s: -s["raw_severity"])
    return smells, note


# --- history ---------------------------------------------------------------

def snapshot_at(root: Path, rev: str, depth, max_files, ud_ratio) -> tuple[list[dict], dict[str, float]]:
    data = git(root, "archive", "--format=tar", rev, binary=True)
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            members = [m for m in tar.getmembers() if m.isfile() or m.isdir()]
            try:
                tar.extractall(tmp, members=members, filter="data")
            except TypeError:  # Python < 3.12 without extraction filters
                tar.extractall(tmp, members=[m for m in members if not m.name.startswith(("/", ".."))])
        graph = load_graph(Path(tmp), depth, max_files)
        return detect(graph, ud_ratio), pagerank(graph["nodes"], graph["adj"])


def apply_history(smells: list[dict], previous: list[dict] | None) -> list[dict]:
    """Match each smell to the previous version (same type; for CD the cycles
    overlap and one contains the other) and set the trend from the number of
    affected vertices. Returns the previous smells that disappeared."""
    if previous is None:
        for s in smells:
            s["trend"] = "single-version"
        return []
    used = set()
    compared = {p["type"] for p in previous} | {"CD", "HL", "UD"}
    for s in smells:
        if s["type"] not in compared:
            s["trend"] = "single-version"
            continue
        cur = set(s["vertices"])
        best, best_overlap = None, 0
        for i, p in enumerate(previous):
            if i in used or p["type"] != s["type"]:
                continue
            prev = set(p["vertices"])
            if s["type"] == "CD":
                ok = prev <= cur or cur <= prev
            else:
                ok = p["subject"] == s["subject"]
            overlap = len(prev & cur)
            if ok and overlap > best_overlap:
                best, best_overlap = i, overlap
        if best is None:
            s["trend"] = "new"
            continue
        used.add(best)
        before = len(previous[best]["vertices"])
        s["previous_size"] = before
        s["trend"] = "increasing" if len(cur) > before else "decreasing" if len(cur) < before else "stable"
    return [p for i, p in enumerate(previous) if i not in used]


# --- index -----------------------------------------------------------------

def compute_index(smells: list[dict], pr: dict[str, float], file_module: dict[str, str],
                  reference: dict | None, icpd_in_index: bool) -> dict:
    ref_sev = {t: sorted(v) for t, v in (reference or {}).get("severity", {}).items()}
    ref_pr = sorted((reference or {}).get("pagerank", []))
    own_sev: dict[str, list[float]] = defaultdict(list)
    for s in smells:
        own_sev[s["type"]].append(s["raw_severity"])
    own_pr = sorted(pr.values())

    included = [s for s in smells if s.get("status") != "false-positive"
                and (s["type"] != "ICPD" or icpd_in_index)]
    W = len({v for s in included for v in s["vertices"]})
    total = 0.0
    for s in smells:
        modules = s.get("modules") or s["vertices"]
        s["pagerank"] = max(pr.get(m, 0.0) for m in modules)
        sev_ref = ref_sev.get(s["type"]) or sorted(own_sev[s["type"]])
        s["severity_q"] = round(quantile(s["raw_severity"], sev_ref), 4)
        s["pagerank_q"] = round(quantile(s["pagerank"], ref_pr or own_pr), 4)
        s["asis"] = round(s["severity_q"] * s["pagerank_q"], 4)
        s["w"] = len(s["vertices"])
        s["history"] = HISTORY_WEIGHT[s["trend"]]
        s["in_index"] = s in included
        term = s["asis"] * s["w"] * s["history"] / W if s["in_index"] and W else 0.0
        s["contribution"] = round(term, 4)
        total += term
    adi = round(total, 4)

    result = {"adi": adi, "W": W, "smells_in_index": len(included),
              "quantile_reference": "external" if reference else "this project"}
    ref_adi = sorted((reference or {}).get("adi", []))
    if len(ref_adi) >= 5:
        q = quantile(adi, ref_adi)
        result.update(adi_quantile=round(q, 4), score=score_1_to_5(q), reference_projects=len(ref_adi))
    else:
        result.update(adi_quantile=None, score=None,
                      score_note="no reference ADI distribution (>= 5 projects): pass --reference to get the 1-5 score")
    by_module: dict[str, float] = defaultdict(float)
    for s in included:
        if not s["contribution"]:
            continue
        mods = [file_module.get(v, v) for v in s["vertices"]]
        for m in mods:
            by_module[m] += s["contribution"] / len(mods)
    result["by_module"] = {m: round(v, 4) for m, v in sorted(by_module.items(), key=lambda kv: -kv[1])}
    return result


# --- findings from the other skills ----------------------------------------

def json_rows(data) -> tuple[list, str | None]:
    """Rows of a findings JSON: a plain list, {"findings": [...]}, or the JSON
    output of the scripts shipped with the other skills."""
    if isinstance(data, list):
        return data, None
    if not isinstance(data, dict):
        return [], None
    if "overall_risk" in data:  # pr-review/scripts/diff_risk.py
        return [{"file": f["path"], "severity": f.get("risk"), "title": ", ".join(f.get("tags", {}))}
                for f in data.get("files", []) if f.get("risk") in ("high", "medium")], "pr-review"
    if "hotspots" in data and "cold_debt" in data:  # tech-debt-refactoring/scripts/debt_hotspots.py
        return [{"file": h["path"], "title": f"churn x complexity score {h['score']}"}
                for h in data["hotspots"] if not h.get("test")], "tech-debt-refactoring"
    if "unreported_files" in data:  # test-gap-analysis/scripts/coverage_gaps.py
        return [{"file": f["file"], "line": (f.get("uncovered_ranges") or [[None]])[0][0],
                 "title": f"line coverage {f.get('line_pct')}%"}
                for f in data.get("files", []) if f.get("uncovered_ranges")], "test-gap-analysis"
    rows = data.get("findings", data.get("items", []))
    if "locked_packages" in data:
        return rows, "dependency-and-supply-chain-check"
    if "files_scanned" in data:
        return rows, "secrets-and-config-check"
    return rows, None


def parse_findings(spec: str) -> list[dict]:
    skill, _, path = spec.rpartition("=") if "=" in spec and not Path(spec).exists() else ("", "", spec)
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    items: list[dict] = []
    if path.endswith(".json"):
        data = json.loads(text)
        rows, guessed = json_rows(data)
        skill = skill or guessed
        for i, r in enumerate(rows, 1):
            if not isinstance(r, dict):
                continue
            where = r.get("where") or r.get("location") or ""
            file = r.get("file") or r.get("path") or (where.rsplit(":", 1)[0] if where else "")
            line = r.get("line") or (where.rsplit(":", 1)[1] if ":" in where else None)
            sev = str(r.get("severity") or r.get("risk") or "").lower() or None
            items.append({"id": str(r.get("id") or f"{Path(path).stem}#{i}"), "file": file,
                          "line": int(str(line)) if str(line).isdecimal() else None,
                          "severity": sev if sev in SEVERITIES else None,
                          "title": r.get("title") or r.get("rule") or r.get("kind") or r.get("message") or "",
                          "status": r.get("status"), "skill": r.get("skill") or skill or None})
        return [x for x in items if x["file"]]

    current: dict | None = None
    for line in text.splitlines():
        m = ID_HEADING.match(line) or ID_ROW.match(line)
        if m:
            current = {"id": m.group(1), "file": None, "line": None, "severity": None, "files": [],
                       "title": re.sub(r"[`*|]", "", m.group(2)).strip()[:120], "status": None, "skill": skill or None}
            items.append(current)
        elif line.startswith("#"):
            current = None
            continue
        if current is None:
            continue
        for loc in LOCATION.finditer(line):
            current["files"].append(loc.group(1))
            if current["file"] is None:
                current["file"], current["line"] = loc.group(1), int(loc.group(2))
        if current["file"] is None and m is None:
            p = PATH_ONLY.search(line)
            if p:
                current["file"] = p.group(1)
        sev = SEVERITY_RE.search(line)
        if sev and current["severity"] is None:
            current["severity"] = sev.group(1).lower()
        st = STATUS_RE.search(line)
        if st:
            current["status"] = "false-positive" if st.group(1).lower().startswith("false") else "accepted"
    for x in items:
        if not x["skill"]:
            match = re.match(r"[A-Z]+", x["id"])
            prefix = match.group(0) if match else ""
            x["skill"] = PREFIX_SKILL.get(prefix)
    return [x for x in items if x["file"]]


def module_for(path: str, file_module: dict[str, str]) -> str | None:
    p = path.lstrip("./")
    if p in file_module:
        return file_module[p]
    hits = [m for f, m in file_module.items() if f.endswith("/" + p) or p.endswith("/" + f)]
    if len(set(hits)) == 1:
        return hits[0]
    # a directory or a non-source file: the longest module whose name prefixes the path
    parent = str(Path(p).parent)
    mods = {m for m in file_module.values() if parent == m or parent.startswith(m + "/") or p.startswith(m + "/")}
    return max(mods, key=len) if mods else None


def link_findings(findings: list[dict], smells: list[dict], file_module: dict[str, str]) -> dict:
    """Attach each finding to the smells whose core modules contain it, and
    match each architectural smell item (AS) of smell-and-security-check to the
    detected smell that covers the most of its modules."""
    unmatched = []
    for f in findings:
        f["module"] = module_for(f["file"], file_module)
        f["modules"] = sorted({m for m in (module_for(x, file_module) for x in f.get("files") or [f["file"]]) if m})
        if f["module"] is None:
            unmatched.append(f)
    for s in smells:
        core = set(s["core"])
        s["findings"] = [f["id"] for f in findings if f["module"] in core or f["file"] in s["vertices"]]
    for f in findings:
        if not f["id"].startswith("AS") or not f["modules"]:
            continue
        mods = set(f["modules"])
        best = max(smells, default=None, key=lambda s: (
            len(mods & set(s["core"])) / len(mods | set(s["core"])), s["type"] == "CD"))
        if best is not None and mods & set(best["core"]):
            best.setdefault("confirmed_by", []).append(f["id"])
            if f.get("status") in ("false-positive", "accepted"):
                best["status"] = f["status"]
    return {"total": len(findings), "unmatched": [f["id"] for f in unmatched]}


def module_table(index: dict, findings: list[dict]) -> list[dict]:
    rows: dict[str, dict] = {}
    for m, share in index["by_module"].items():
        rows[m] = {"module": m, "adi_share": share, "findings": Counter(), "skills": set(), "ids": []}
    for f in findings:
        m = f.get("module")
        if m is None:
            continue
        r = rows.setdefault(m, {"module": m, "adi_share": 0.0, "findings": Counter(), "skills": set(), "ids": []})
        r["findings"][f["severity"] or "unrated"] += 1
        r["skills"].add(f["skill"] or "?")
        r["ids"].append(f["id"])
    out = []
    for r in rows.values():
        high = r["findings"]["critical"] + r["findings"]["high"]
        r["hotspot"] = bool(r["adi_share"] and high)
        out.append({**r, "findings": dict(r["findings"]), "skills": sorted(r["skills"])})
    out.sort(key=lambda r: (not r["hotspot"], -r["adi_share"], -sum(r["findings"].values())))
    return out


# --- reference -------------------------------------------------------------

def raw_of(run: dict) -> dict:
    return run.get("raw") or {}


def build_reference(out: Path, runs: list[Path]) -> int:
    loaded = [json.loads(p.read_text()) for p in runs]
    sev: dict[str, list[float]] = defaultdict(list)
    prs: list[float] = []
    for r in loaded:
        for s in raw_of(r).get("smells", []):
            sev[s["type"]].append(s["raw_severity"])
        prs.extend(raw_of(r).get("pagerank", []))
    ref = {"projects": len(loaded), "severity": {t: sorted(v) for t, v in sev.items()}, "pagerank": sorted(prs)}
    adis = []
    for r in loaded:
        raw = raw_of(r)
        smells = [dict(s) for s in raw.get("smells", [])]
        pr = dict(zip(raw.get("pagerank_modules", []), raw.get("pagerank", [])))
        idx = compute_index(smells, pr, {}, {"severity": ref["severity"], "pagerank": ref["pagerank"]},
                            raw.get("icpd_in_index", False))
        adis.append(idx["adi"])
    ref["adi"] = sorted(adis)
    out.write_text(json.dumps(ref, indent=1) + "\n")
    print(f"reference with {len(loaded)} projects written to {out}")
    return 0


# --- report ----------------------------------------------------------------

def fmt_vertices(vs: list[str], n: int = 4) -> str:
    return ", ".join(vs[:n]) + (f" (+{len(vs) - n})" if len(vs) > n else "")


def print_report(r: dict, top: int) -> None:
    idx = r["index"]
    print(f"# Architectural Debt Index: {r['root']}")
    print(f"{r['files']} source files, {r['modules']} modules, {len(r['smells'])} architectural smells "
          f"({', '.join(f'{k} {v}' for k, v in r['counts'].items()) or 'none'})\n")
    score = f"score {idx['score']}/5 (quantile {idx['adi_quantile']} of {idx['reference_projects']} reference projects)" \
        if idx["score"] else idx["score_note"]
    print(f"**ADI = {idx['adi']}** over W = {idx['W']} affected vertices; {score}.")
    print(f"Quantiles from: {idx['quantile_reference']}. History: {r['history_source']}.")
    if r.get("previous_adi") is not None:
        print(f"Previous ADI: {r['previous_adi']} (delta {round(idx['adi'] - r['previous_adi'], 4):+}).")
    print("\n## Smells by contribution")
    print("| Id | Type | Vertices | Severity (raw → q) | PageRank (→ q) | ASIS | w | History | Contribution | Findings |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for s in r["smells"][:top]:
        hist = f"{s['trend']} ({s['history']:g})"
        flag = "" if s["in_index"] else " (not in index)"
        fnd = ", ".join(s.get("findings", [])[:6]) or "-"
        print(f"| {s['id']} | {s['type']}{flag} | {fmt_vertices(s['vertices'])} | {s['raw_severity']} → {s['severity_q']} | "
              f"{s['pagerank']:.2f} → {s['pagerank_q']} | {s['asis']} | {s['w']} | {hist} | {s['contribution']} | {fnd} |")
    if len(r["smells"]) > top:
        print(f"\n{len(r['smells']) - top} more smells omitted (--top).")
    for s in r["smells"][:top]:
        print(f"\n### {s['id']} — {SMELL_NAMES[s['type']]}: {s['subject']}")
        print(f"- Severity basis: {s['severity_basis']}")
        if s.get("confirmed_by"):
            print(f"- Matched smell-and-security-check items: {', '.join(s['confirmed_by'])}"
                  + (f" (status: {s['status']})" if s.get("status") else ""))
        for e in s["evidence"][:6]:
            where = f" ({e['where']}, {e['count']} imports)" if "where" in e else f" ({e['co_changes']} co-changes)"
            print(f"- {e['from']} -> {e['to']}{where}")
    if r.get("resolved"):
        print(f"\n## Resolved since the previous version ({len(r['resolved'])})")
        for p in r["resolved"]:
            print(f"- {p['type']} {fmt_vertices(p['vertices'])}")
    if r.get("module_table"):
        print("\n## Modules: architectural debt and findings from the other skills")
        print("| Module | ADI share | Findings by severity | Skills | Ids | Hotspot |")
        print("|---|---|---|---|---|---|")
        for m in r["module_table"][:top]:
            f = ", ".join(f"{k} {v}" for k, v in sorted(m["findings"].items(), key=lambda kv: SEVERITIES.index(kv[0]) if kv[0] in SEVERITIES else 9)) or "-"
            print(f"| {m['module']} | {m['adi_share']} | {f} | {', '.join(m['skills']) or '-'} | "
                  f"{', '.join(m['ids'][:6]) or '-'} | {'yes' if m['hotspot'] else ''} |")
        fl = r["findings_summary"]
        if fl["unmatched"]:
            print(f"\n{len(fl['unmatched'])} of {fl['total']} findings map to no module: {', '.join(fl['unmatched'][:10])}")
    if r["notes"]:
        print("\n## Limits")
        for n in r["notes"]:
            print(f"- {n}")
    print("\nEdges come from pattern matching and co-changes from git: confirm each smell in the source before reporting it.")


def check_samples(samples: object, field: str) -> None:
    if not isinstance(samples, list) or any(
        type(n) not in (int, float) or not math.isfinite(n) or n < 0 for n in samples
    ):
        raise ValueError(f"{field} must contain finite nonnegative numbers")


def validate_reference(ref: dict) -> None:
    if not isinstance(ref, dict) or not isinstance(ref.get("severity", {}), dict):
        raise ValueError("invalid reference structure")
    for field in ("adi", "pagerank"):
        check_samples(ref.get(field, []), field)
    for name, values in ref.get("severity", {}).items():
        check_samples(values, name)
    count = len(ref.get("adi", []))
    if "projects" in ref and (type(ref["projects"]) is not int or ref["projects"] != count):
        raise ValueError("projects must match the number of ADI values")
    if not (count or ref.get("pagerank") or any(ref.get("severity", {}).values())):
        raise ValueError("empty reference")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--depth", type=int, default=None, help="keep only the first N module segments")
    ap.add_argument("--max-files", type=int, default=20000)
    ap.add_argument("--ud-ratio", type=float, default=0.3, help="UD when more than this share of dependencies is less stable")
    ap.add_argument("--previous", type=Path, help="JSON output of an earlier run, for the History factor")
    ap.add_argument("--previous-rev", help="git revision to compare with, for the History factor")
    ap.add_argument("--icpd", action="store_true", help="detect implicit cross-package dependencies from git history")
    ap.add_argument("--icpd-in-index", action="store_true", help="also add ICPD to the index (implies --icpd)")
    ap.add_argument("--since", default=None, help="git log window for ICPD, e.g. 2025-01-01 or '12 months ago'")
    ap.add_argument("--min-support", type=int, default=3)
    ap.add_argument("--min-confidence", type=float, default=0.5)
    ap.add_argument("--max-commit-files", type=int, default=30, help="ignore larger commits for co-changes")
    ap.add_argument("--findings", action="append", default=[], metavar="[SKILL=]FILE",
                    help="report (.md) or JSON findings of another skill; repeatable")
    ap.add_argument("--reference", type=Path, help="reference distributions built with --build-reference")
    ap.add_argument("--build-reference", type=Path, metavar="OUT", help="merge the given JSON runs into a reference")
    ap.add_argument("runs", nargs="*", type=Path, help=argparse.SUPPRESS)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--fail-above", type=float, default=None, help="exit 1 if ADI is above this value")
    ap.add_argument("--fail-on-increase", action="store_true", help="exit 1 if ADI grew since the previous version")
    args = ap.parse_args()

    if args.fail_above is not None and (not math.isfinite(args.fail_above) or args.fail_above < 0):
        ap.error("--fail-above requires a finite nonnegative threshold")
    if not 0 <= args.ud_ratio <= 1 or not 0 <= args.min_confidence <= 1:
        ap.error("ratios and confidence must be between zero and one")
    if args.fail_on_increase and not (args.previous or args.previous_rev):
        ap.error("--fail-on-increase requires --previous or --previous-rev")

    if args.build_reference:
        runs = [Path(args.path), *args.runs] if args.path != "." else args.runs
        if not runs:
            print("--build-reference needs at least one JSON run", file=sys.stderr)
            return 2
        return build_reference(args.build_reference, runs)

    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    if args.previous and args.previous_rev:
        print("use either --previous or --previous-rev", file=sys.stderr)
        return 2
    notes = []
    graph = load_graph(root, args.depth, args.max_files)
    smells = detect(graph, args.ud_ratio)
    if args.icpd or args.icpd_in_index:
        icpd, note = detect_icpd(root, graph, args.since, args.min_support, args.min_confidence, args.max_commit_files)
        smells += icpd
        if note:
            notes.append(note)

    previous, previous_adi, previous_pr = None, None, None
    history_source = "single version (History = 1)"
    try:
        if args.previous:
            prev = json.loads(args.previous.read_text())
            if not isinstance(prev, dict) or not isinstance(prev.get("index", {}), dict) or not isinstance(prev.get("smells"), list):
                raise ValueError("expected an ADI report with a smells list")
            previous = prev["smells"]
            previous_adi = prev.get("index", {}).get("adi")
            if previous_adi is not None or args.fail_on_increase:
                if type(previous_adi) not in (int, float) or not math.isfinite(previous_adi) or previous_adi < 0:
                    raise ValueError("expected a finite nonnegative previous ADI")
            history_source = f"compared with {args.previous}"
        elif args.previous_rev:
            previous, previous_pr = snapshot_at(root, args.previous_rev, args.depth, args.max_files, args.ud_ratio)
            history_source = f"compared with {args.previous_rev}"
    except (OSError, ValueError, OverflowError, RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"cannot load the previous version: {e}", file=sys.stderr)
        return 2
    if args.previous_rev:
        notes.append("previous version from --previous-rev: CD, HL and UD only (no ICPD); "
                     "its ADI uses History = 1 and the same quantile reference")
    resolved = apply_history(smells, [p for p in previous if p["type"] != "ICPD" or args.icpd] if previous is not None else None)

    findings = []
    for spec in args.findings:
        try:
            findings += parse_findings(spec)
        except (OSError, ValueError, OverflowError) as e:
            print(f"cannot read findings {spec}: {e}", file=sys.stderr)
            return 2
    findings_summary = link_findings(findings, smells, graph["file_module"]) if findings else {"total": 0, "unmatched": []}

    reference = None
    if args.reference:
        try:
            reference = json.loads(args.reference.read_text())
            validate_reference(reference)
        except (OSError, ValueError, OverflowError) as e:
            print(f"cannot read reference: {e}", file=sys.stderr)
            return 2
    else:
        notes.append("quantiles computed within this project: the ADI ranks smells inside the project "
                     "but is not comparable across projects without --reference")
    pr = pagerank(graph["nodes"], graph["adj"])
    index = compute_index(smells, pr, graph["file_module"], reference, args.icpd_in_index)
    if previous_pr is not None and previous is not None:
        prev_smells = [dict(p, trend="single-version") for p in previous]
        previous_adi = compute_index(prev_smells, previous_pr, {}, reference, False)["adi"]

    smells.sort(key=lambda s: (-s["contribution"], -s["asis"], s["type"], s["subject"]))
    for i, s in enumerate(smells, 1):
        s["id"] = f"AD{i}"
    if not (args.icpd or args.icpd_in_index):
        notes.append("ICPD (co-change without imports) not checked: add --icpd in a git checkout")
    elif not args.icpd_in_index:
        notes.append("ICPD smells are listed but not in the index, as in the paper; --icpd-in-index adds them")
    result = {
        "root": str(root), "files": graph["files"], "modules": len(graph["nodes"]),
        "counts": dict(Counter(s["type"] for s in smells)),
        "index": index, "previous_adi": previous_adi, "history_source": history_source,
        "smells": smells, "resolved": resolved,
        "findings": findings, "findings_summary": findings_summary,
        "module_table": module_table(index, findings) if findings else [],
        "notes": notes,
        "raw": {"smells": [{k: s[k] for k in ("type", "subject", "vertices", "raw_severity", "trend")} | ({"modules": s["modules"]} if "modules" in s else {})
                           for s in smells if s.get("status") != "false-positive"],
                "pagerank_modules": list(pr), "pagerank": list(pr.values()),
                "icpd_in_index": args.icpd_in_index},
    }
    if args.json:
        json.dump(result, sys.stdout, indent=2, default=sorted)
        print()
    else:
        print_report(result, args.top)
    if args.fail_above is not None and index["adi"] > args.fail_above:
        return 1
    if args.fail_on_increase and previous_adi is not None and index["adi"] > previous_adi:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
