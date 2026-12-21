#!/usr/bin/env python3
"""Measure a command before and after a change, and compare the two runs.

Standard library only. It runs only the command you give it, and writes only
the --out file you name.

    # 1. measure the baseline (on the unchanged code)
    python3 bench_compare.py run --name before --runs 15 --warmup 3 --out before.json -- python3 app.py --report
    # 2. apply the change, then measure again with the same command and settings
    python3 bench_compare.py run --name after --runs 15 --warmup 3 --out after.json -- python3 app.py --report
    # 3. compare: medians, spread, p95, bootstrap 95% CI of the ratio, Mann-Whitney p-value,
    #    verdict, and whether the program printed the same output before and after
    python3 bench_compare.py compare before.json after.json --require-same-output
    # 4. paste the numbers instead of retyping them, then check the written report
    python3 bench_compare.py table before.json after.json
    python3 bench_compare.py verify report.md before.json after.json --evidence profile.txt

`compare` also accepts plain-text files with one sample per line (any unit, the
same in both files), so numbers from pytest-benchmark, JMH, hyperfine, k6,
EXPLAIN ANALYZE timings or a load test can be compared the same way.
Exit code of `compare`: 0 = improved or unchanged, 1 = regression beyond the
threshold (handy as a CI guard with --fail-on-regression) or, with
--require-same-output, a different output, 2 = bad input.

`verify` reads a report and lists every timing, ratio, percentage and memory
figure that matches no value of the given measurements (summaries, the
comparison of the first two, and any number in the --evidence files, such as
saved profiler or EXPLAIN output). Lines that say "estimate" are skipped.
Exit code of `verify`: 0 = every figure traced, 1 = untraced figures, 2 = bad input.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

try:
    import resource  # Unix only
except ImportError:  # pragma: no cover - Windows
    resource = None


# ---------------------------------------------------------------- statistics

def percentile(sorted_xs: list[float], q: float) -> float:
    """Linear-interpolated percentile, q in [0, 100]."""
    if not sorted_xs:
        return float("nan")
    k = (len(sorted_xs) - 1) * q / 100
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return sorted_xs[int(k)]
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (k - lo)


def summary(xs: list[float]) -> dict[str, float]:
    s = sorted(xs)
    med = statistics.median(s)
    mad = statistics.median(abs(x - med) for x in s)
    return {
        "n": len(s),
        "min": s[0],
        "median": med,
        "mean": statistics.fmean(s),
        "stdev": statistics.stdev(s) if len(s) > 1 else 0.0,
        "mad": mad,
        "p90": percentile(s, 90),
        "p95": percentile(s, 95),
        "max": s[-1],
        "cv": (statistics.stdev(s) / statistics.fmean(s)) if len(s) > 1 and statistics.fmean(s) else 0.0,
    }


def bootstrap_ratio_ci(a: list[float], b: list[float], iters: int = 5000, seed: int = 1) -> tuple[float, float]:
    """95% CI of median(b) / median(a) by resampling both groups."""
    rng = random.Random(seed)
    ratios = []
    for _ in range(iters):
        ma = statistics.median(rng.choices(a, k=len(a)))
        mb = statistics.median(rng.choices(b, k=len(b)))
        if ma > 0:
            ratios.append(mb / ma)
    ratios.sort()
    return percentile(ratios, 2.5), percentile(ratios, 97.5)


def mann_whitney_p(a: list[float], b: list[float]) -> float:
    """Two-sided Mann-Whitney U test, normal approximation with tie correction."""
    n1, n2 = len(a), len(b)
    combined = sorted([(x, 0) for x in a] + [(x, 1) for x in b])
    ranks = [0.0] * len(combined)
    tie_term = 0.0
    i = 0
    while i < len(combined):
        j = i
        while j + 1 < len(combined) and combined[j + 1][0] == combined[i][0]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[k] = avg
        t = j - i + 1
        tie_term += t ** 3 - t
        i = j + 1
    r1 = sum(r for r, (_, g) in zip(ranks, combined) if g == 0)
    u1 = r1 - n1 * (n1 + 1) / 2
    mu = n1 * n2 / 2
    n = n1 + n2
    var = n1 * n2 / 12 * ((n + 1) - tie_term / (n * (n - 1)))
    if var <= 0:
        return 1.0
    z = (abs(u1 - mu) - 0.5) / math.sqrt(var)
    return max(0.0, min(1.0, math.erfc(max(z, 0.0) / math.sqrt(2))))


# ---------------------------------------------------------------- run

def max_rss_kb() -> float | None:
    if resource is None:
        return None
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return rss / 1024 if sys.platform == "darwin" else float(rss)  # macOS reports bytes


def children_cpu_ms() -> float | None:
    if resource is None:
        return None
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (usage.ru_utime + usage.ru_stime) * 1000


def environment() -> dict[str, object]:
    env: dict[str, object] = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpus": os.cpu_count(),
        "machine": platform.machine(),
    }
    if hasattr(os, "getloadavg"):
        env["loadavg_1m"] = round(os.getloadavg()[0], 2)
    return env


def cmd_run(args: argparse.Namespace) -> int:
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("error: give the command after --", file=sys.stderr)
        return 2
    samples: list[float] = []
    cpu_samples: list[float] = []
    digests: set[str] = set()
    output = b""
    total = args.warmup + args.runs
    for i in range(total):
        cpu0 = children_cpu_ms()
        t0 = time.perf_counter()
        proc = subprocess.run(command, stdout=subprocess.PIPE,
                              stderr=None if args.show_stderr else subprocess.DEVNULL,
                              timeout=args.timeout)
        elapsed = time.perf_counter() - t0
        cpu1 = children_cpu_ms()
        if proc.returncode != 0:
            print(f"error: command exited with {proc.returncode} on run {i + 1}; "
                  "a failing command is not a benchmark", file=sys.stderr)
            return 2
        output = proc.stdout
        digests.add(hashlib.sha256(output).hexdigest())
        if i >= args.warmup:
            samples.append(elapsed * 1000)
            if cpu0 is not None and cpu1 is not None:
                cpu_samples.append(cpu1 - cpu0)
    if args.save_output:
        Path(args.save_output).write_bytes(output)
    result = {
        "name": args.name,
        "command": command,
        "unit": "ms",
        "warmup": args.warmup,
        "samples": samples,
        "summary": summary(samples),
        "cpu_ms": summary(cpu_samples) if cpu_samples else None,
        "output_sha256": digests.pop() if len(digests) == 1 else None,
        "output_stable": len(digests) <= 1,
        "output_bytes": len(output),
        "max_rss_kb": max_rss_kb(),
        "environment": environment(),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    s = result["summary"]
    print(f"{args.name}: n={s['n']} median={s['median']:.2f} ms p95={s['p95']:.2f} ms "
          f"cv={s['cv']:.1%} -> {args.out}")
    cpu = result["cpu_ms"]
    if cpu:
        print(f"{args.name}: CPU (user+sys) median={cpu['median']:.2f} ms; "
              f"wall/CPU={s['median'] / cpu['median']:.2f}" if cpu["median"] else
              f"{args.name}: CPU (user+sys) median=0 ms")
    if s["cv"] > 0.10:
        print("warning: coefficient of variation above 10%: the machine is noisy or the "
              "workload is unstable; add runs, close other load, or pin CPU frequency", file=sys.stderr)
    if not result["output_stable"]:
        print("warning: the command printed different output across runs: the output "
              "cannot prove that a change kept the behaviour", file=sys.stderr)
    return 0


# ---------------------------------------------------------------- compare

def load(path: str) -> tuple[str, list[float], str, dict]:
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict) and "samples" in data:
        return data.get("name", path), [float(x) for x in data["samples"]], data.get("unit", ""), data
    if isinstance(data, list):
        return path, [float(x) for x in data], "", {}
    xs = [float(line.split()[0]) for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    return path, xs, "", {}


def comparison(before: str, after: str, threshold: float = 0.05, alpha: float = 0.05,
               higher_is_better: bool = False) -> dict:
    """Compare two sample files; raise ValueError on unusable input."""
    name_a, a, unit_a, meta_a = load(before)
    name_b, b, unit_b, meta_b = load(after)
    if len(a) < 2 or len(b) < 2:
        raise ValueError("need at least 2 samples on each side")
    if unit_a and unit_b and unit_a != unit_b:
        raise ValueError(f"units differ ({unit_a} vs {unit_b})")
    unit = unit_a or unit_b
    sa, sb = summary(a), summary(b)
    ratio = sb["median"] / sa["median"] if sa["median"] else float("nan")
    lo, hi = bootstrap_ratio_ci(a, b)
    p = mann_whitney_p(a, b)
    lower_is_better = not higher_is_better
    improved = (ratio < 1) if lower_is_better else (ratio > 1)
    significant = p < alpha and not (lo <= 1 <= hi)
    meaningful = abs(ratio - 1) >= threshold
    if significant and meaningful:
        verdict = "improved" if improved else "regressed"
    elif significant:
        verdict = "changed below threshold"
    else:
        verdict = "no significant change"
    warnings = []
    if min(len(a), len(b)) < 5:
        warnings.append("fewer than 5 samples on one side: the result is weak, add runs")
    for label, s in (("before", sa), ("after", sb)):
        if s["cv"] > 0.10:
            warnings.append(f"{label}: coefficient of variation {s['cv']:.0%} (> 10%): noisy measurement")
    if meta_a.get("command") and meta_b.get("command") and meta_a["command"] != meta_b["command"]:
        warnings.append("the two runs used different commands: check it is the same workload")
    env_a, env_b = meta_a.get("environment", {}), meta_b.get("environment", {})
    for key in ("platform", "cpus", "machine", "python"):
        if env_a.get(key) and env_b.get(key) and env_a[key] != env_b[key]:
            warnings.append(f"environment differs ({key}): {env_a[key]} vs {env_b[key]}")
    same_output = None
    if "output_sha256" in meta_a and "output_sha256" in meta_b:
        if meta_a["output_sha256"] and meta_b["output_sha256"]:
            same_output = meta_a["output_sha256"] == meta_b["output_sha256"]
            if not same_output:
                warnings.append("the output differs between before and after: the change altered "
                                "the result, so it is a bug until proven otherwise")
        else:
            warnings.append("the output varied across runs: identical output cannot be checked")
    return {
        "before": {"name": name_a, **sa, "max_rss_kb": meta_a.get("max_rss_kb")},
        "after": {"name": name_b, **sb, "max_rss_kb": meta_b.get("max_rss_kb")},
        "unit": unit,
        "ratio_median": ratio,
        "change_pct": (ratio - 1) * 100,
        "speedup": (1 / ratio) if ratio and lower_is_better else ratio,
        "ci95_ratio": [lo, hi],
        "mann_whitney_p": p,
        "verdict": verdict,
        "same_output": same_output,
        "cpu_ms_median": [(m.get("cpu_ms") or {}).get("median") for m in (meta_a, meta_b)],
        "warnings": warnings,
    }


def cmd_compare(args: argparse.Namespace) -> int:
    try:
        result = comparison(args.before, args.after, args.threshold, args.alpha, args.higher_is_better)
    except (OSError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    sa, sb, unit = result["before"], result["after"], result["unit"]
    lo, hi = result["ci95_ratio"]
    p, verdict = result["mann_whitney_p"], result["verdict"]
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        u = f" {unit}" if unit else ""
        print(f"{'':8}{'n':>4}{'median':>12}{'p95':>12}{'min':>12}{'cv':>8}")
        for label, s in (("before", sa), ("after", sb)):
            print(f"{label:8}{s['n']:>4}{s['median']:>12.3f}{s['p95']:>12.3f}{s['min']:>12.3f}{s['cv']:>8.1%}")
        print(f"\nmedian change: {result['change_pct']:+.1f}%{u and ' (' + unit + ')'}  "
              f"speedup x{result['speedup']:.2f}  95% CI of after/before: [{lo:.3f}, {hi:.3f}]  "
              f"Mann-Whitney p={p:.4f}")
        if sa.get("max_rss_kb") and sb.get("max_rss_kb"):
            print(f"peak RSS: {sa['max_rss_kb']:.0f} KB -> {sb['max_rss_kb']:.0f} KB")
        if result["same_output"] is not None:
            print(f"same output: {'yes' if result['same_output'] else 'NO'}")
        print(f"verdict: {verdict}")
        for w in result["warnings"]:
            print(f"warning: {w}")
    if args.fail_on_regression and verdict == "regressed":
        return 1
    if args.require_same_output and result["same_output"] is not True:
        print("error: identical output before and after is not proven", file=sys.stderr)
        return 1
    return 0


# ---------------------------------------------------------------- table and verify

def fmt(x: float, digits: int = 1) -> str:
    return f"{x:,.{digits}f}"


def cmd_table(args: argparse.Namespace) -> int:
    try:
        r = comparison(args.before, args.after, args.threshold, args.alpha, args.higher_is_better)
    except (OSError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    a, b, u = r["before"], r["after"], r["unit"] or "units"
    lo, hi = r["ci95_ratio"]
    method = f"n={a['n']} / {b['n']}, `bench_compare.py`, 95% CI of after/before [{lo:.3f}, {hi:.3f}], {r['verdict']}"
    print("| Metric | Before | After | Change | n / method |")
    print("|---|---|---|---|---|")
    print(f"| median | {fmt(a['median'])} {u} | {fmt(b['median'])} {u} | "
          f"{r['change_pct']:+.1f}% (x{r['speedup']:.2f}) | {method} |")
    print(f"| p95 | {fmt(a['p95'])} {u} | {fmt(b['p95'])} {u} | "
          f"{(b['p95'] / a['p95'] - 1) * 100 if a['p95'] else float('nan'):+.1f}% | same runs |")
    print(f"| spread (cv) | {a['cv']:.1%} | {b['cv']:.1%} | | same runs |")
    if a.get("max_rss_kb") and b.get("max_rss_kb"):
        print(f"| peak RSS | {a['max_rss_kb'] / 1024:.1f} MB | {b['max_rss_kb'] / 1024:.1f} MB | "
              f"{(b['max_rss_kb'] / a['max_rss_kb'] - 1) * 100:+.1f}% | largest child process |")
    if r["same_output"] is not None:
        print(f"| same output | | | {'yes' if r['same_output'] else 'NO'} | SHA-256 of stdout |")
    return 0


NUMBER = r"(\d{1,3}(?:[,\u202f\u00a0]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
UNITS = {"ns": ("time", 1e-6), "us": ("time", 1e-3), "\u00b5s": ("time", 1e-3), "ms": ("time", 1.0),
         "s": ("time", 1000.0), "sec": ("time", 1000.0), "secs": ("time", 1000.0),
         "second": ("time", 1000.0), "seconds": ("time", 1000.0), "milliseconds": ("time", 1.0), "min": ("time", 60000.0),
         "kb": ("mem", 1.0), "kib": ("mem", 1.0), "mb": ("mem", 1024.0), "mib": ("mem", 1024.0),
         "gb": ("mem", 1024.0 ** 2), "gib": ("mem", 1024.0 ** 2), "%": ("pct", 1.0),
         "x": ("ratio", 1.0), "\u00d7": ("ratio", 1.0)}
FIGURE = re.compile(r"(?<![\w.])(?:[x\u00d7]\s?" + NUMBER + r"(?!\.?\d|\w)|" + NUMBER +
                    r"\s?(ns|us|\u00b5s|milliseconds|ms|seconds|second|secs|sec|min|s|kib|kb|mib|mb|gib|gb|%|x|\u00d7)"
                    r"(?![a-z0-9])(?!\s?(?:CI|confidence|percentile|quantile)))",
                    re.IGNORECASE)


def figures(line: str) -> list[tuple[str, str, float, float, int]]:
    """(text, kind, value as written, scale to the base unit, decimals) per unit-bearing number."""
    out = []
    for m in FIGURE.finditer(line):
        raw, unit = (m.group(1), "x") if m.group(1) else (m.group(2), m.group(3).lower())
        clean = re.sub(r"[,\u202f\u00a0]", "", raw)
        decimals = len(clean.split(".")[1]) if "." in clean else 0
        kind, scale = UNITS[unit]
        out.append((m.group(0).strip(), kind, float(clean), scale, decimals))
    return out


def candidates(paths: list[str], evidence: list[str]) -> dict[str, list[float]]:
    values: dict[str, list[float]] = {"time": [], "mem": [], "pct": [], "ratio": [], "any": []}
    metas = []
    for path in paths:
        _, xs, unit, meta = load(path)
        metas.append(meta)
        s = summary(xs)
        kind = "time" if unit in ("", "ms") else "any"
        values[kind] += [s[k] for k in ("min", "median", "mean", "stdev", "mad", "p90", "p95", "max")] + xs
        values["pct"].append(s["cv"] * 100)
        values["any"] += [s["n"]]
        cpu = meta.get("cpu_ms") or {}
        values["time"] += [cpu[k] for k in ("min", "median", "mean", "p95", "max") if k in cpu]
        if meta.get("max_rss_kb"):  # KiB; also accept decimal MB (KB / 1000)
            values["mem"] += [meta["max_rss_kb"], meta["max_rss_kb"] * 1024 / 1000]
    if len(paths) >= 2:
        for before, after in zip(paths, paths[1:]):
            r = comparison(before, after)
            ratio = r["ratio_median"]
            values["ratio"] += [r["speedup"], ratio, 1 / ratio if ratio else 0.0, *r["ci95_ratio"]]
            values["pct"] += [abs(r["change_pct"]), *(abs(1 - c) * 100 for c in r["ci95_ratio"])]
            a, b = r["before"], r["after"]
            if a["p95"]:
                values["pct"].append(abs(b["p95"] / a["p95"] - 1) * 100)
                values["ratio"] += [a["p95"] / b["p95"] if b["p95"] else 0.0]
            if a.get("max_rss_kb") and b.get("max_rss_kb"):
                values["pct"].append(abs(b["max_rss_kb"] / a["max_rss_kb"] - 1) * 100)
            values["any"].append(r["mann_whitney_p"])
    for path in evidence:
        for m in re.finditer(NUMBER, Path(path).read_text(encoding="utf-8", errors="replace")):
            values["any"].append(float(re.sub(r"[,\u202f\u00a0]", "", m.group(1))))
    return values


def close(candidate: float, written: float, decimals: int) -> bool:
    """True if `written` is `candidate` rounded to the shown decimals or to 3 significant digits."""
    candidate = abs(candidate)
    return (abs(candidate - written) <= 0.5 * 10 ** -decimals + 1e-9 * max(1.0, candidate)
            or abs(candidate - written) <= 0.005 * candidate)


def traced(kind: str, written: float, scale: float, decimals: int, values: dict[str, list[float]]) -> bool:
    # measured values are in the base unit (ms, KiB); quoted raw numbers are taken as written
    return (any(close(c / scale, written, decimals) for c in values[kind])
            or any(close(c, written, decimals) for c in values["any"]))


def cmd_verify(args: argparse.Namespace) -> int:
    try:
        values = candidates(args.measurements, args.evidence)
        lines = Path(args.report).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError, KeyError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    skipping = False
    untraced = []
    checked = 0
    for no, line in enumerate(lines, 1):
        if line.startswith("#"):
            skipping = bool(re.search(r"estimat|not measured", line, re.IGNORECASE))
        if skipping or re.search(r"estimat|~|\u2248|reference measurement", line, re.IGNORECASE):
            continue
        for text, kind, written, scale, decimals in figures(line):
            checked += 1
            if not traced(kind, written, scale, decimals, values):
                untraced.append((no, text, line.strip()))
    if args.json:
        print(json.dumps({"checked": checked, "untraced": [
            {"line": n, "figure": t, "text": x} for n, t, x in untraced]}, indent=2))
    else:
        for n, t, x in untraced:
            print(f"{args.report}:{n}: untraced figure {t!r}: {x[:120]}")
        print(f"{checked} figures checked, {len(untraced)} untraced")
    return 1 if untraced else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="time a command N times and save the samples")
    run.add_argument("--name", default="run")
    run.add_argument("--runs", type=int, default=10)
    run.add_argument("--warmup", type=int, default=2)
    run.add_argument("--timeout", type=float, default=None, help="seconds per run")
    run.add_argument("--out", required=True)
    run.add_argument("--show-stderr", action="store_true")
    run.add_argument("--save-output", help="write the stdout of the last run to this file")
    run.add_argument("command", nargs=argparse.REMAINDER)
    run.set_defaults(func=cmd_run)

    cmp_ = sub.add_parser("compare", help="compare two runs (JSON from `run`, a JSON list, or one number per line)")
    cmp_.add_argument("before")
    cmp_.add_argument("after")
    cmp_.add_argument("--threshold", type=float, default=0.05, help="smallest relative change that counts (default 0.05 = 5%%)")
    cmp_.add_argument("--alpha", type=float, default=0.05)
    cmp_.add_argument("--higher-is-better", action="store_true", help="for throughput (req/s, ops/s)")
    cmp_.add_argument("--fail-on-regression", action="store_true")
    cmp_.add_argument("--require-same-output", action="store_true",
                      help="exit 1 unless both runs printed the same output (needs JSON from `run`)")
    cmp_.add_argument("--json", action="store_true")
    cmp_.set_defaults(func=cmd_compare)

    tab = sub.add_parser("table", help="print the before/after rows of the report from two runs")
    tab.add_argument("before")
    tab.add_argument("after")
    tab.add_argument("--threshold", type=float, default=0.05)
    tab.add_argument("--alpha", type=float, default=0.05)
    tab.add_argument("--higher-is-better", action="store_true")
    tab.set_defaults(func=cmd_table)

    ver = sub.add_parser("verify", help="list figures in a report that no measurement supports")
    ver.add_argument("report")
    ver.add_argument("measurements", nargs="*", help="JSON from `run` or sample files, in before, after order")
    ver.add_argument("--evidence", action="append", default=[],
                     help="saved raw output (profile, EXPLAIN ANALYZE, query log) whose numbers may be quoted")
    ver.add_argument("--json", action="store_true")
    ver.set_defaults(func=cmd_verify)

    args = parser.parse_args()
    if args.cmd == "run" and (args.runs < 1 or args.warmup < 0):
        parser.error("--runs must be >= 1 and --warmup >= 0")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
