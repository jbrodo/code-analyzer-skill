#!/usr/bin/env python3
"""Measure a command before and after a change, and compare the two runs.

Standard library only. It runs only the command you give it, and writes only
the --out file you name.

    # 1. measure the baseline (on the unchanged code)
    python3 bench_compare.py run --name before --runs 15 --warmup 3 --out before.json -- python3 app.py --report
    # 2. apply the change, then measure again with the same command and settings
    python3 bench_compare.py run --name after --runs 15 --warmup 3 --out after.json -- python3 app.py --report
    # 3. compare: medians, spread, p95, bootstrap 95% CI of the ratio, Mann-Whitney p-value, verdict
    python3 bench_compare.py compare before.json after.json

`compare` also accepts plain-text files with one sample per line (any unit, the
same in both files), so numbers from pytest-benchmark, JMH, hyperfine, k6,
EXPLAIN ANALYZE timings or a load test can be compared the same way.
Exit code of `compare`: 0 = improved or unchanged, 1 = regression beyond the
threshold (handy as a CI guard with --fail-on-regression), 2 = bad input.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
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
    samples = []
    total = args.warmup + args.runs
    for i in range(total):
        t0 = time.perf_counter()
        proc = subprocess.run(command, stdout=subprocess.DEVNULL,
                              stderr=None if args.show_stderr else subprocess.DEVNULL,
                              timeout=args.timeout)
        elapsed = time.perf_counter() - t0
        if proc.returncode != 0:
            print(f"error: command exited with {proc.returncode} on run {i + 1}; "
                  "a failing command is not a benchmark", file=sys.stderr)
            return 2
        if i >= args.warmup:
            samples.append(elapsed * 1000)
    result = {
        "name": args.name,
        "command": command,
        "unit": "ms",
        "warmup": args.warmup,
        "samples": samples,
        "summary": summary(samples),
        "max_rss_kb": max_rss_kb(),
        "environment": environment(),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    s = result["summary"]
    print(f"{args.name}: n={s['n']} median={s['median']:.2f} ms p95={s['p95']:.2f} ms "
          f"cv={s['cv']:.1%} -> {args.out}")
    if s["cv"] > 0.10:
        print("warning: coefficient of variation above 10%: the machine is noisy or the "
              "workload is unstable; add runs, close other load, or pin CPU frequency", file=sys.stderr)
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


def cmd_compare(args: argparse.Namespace) -> int:
    try:
        name_a, a, unit_a, meta_a = load(args.before)
        name_b, b, unit_b, meta_b = load(args.after)
    except (OSError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    if len(a) < 2 or len(b) < 2:
        print("error: need at least 2 samples on each side", file=sys.stderr)
        return 2
    if unit_a and unit_b and unit_a != unit_b:
        print(f"error: units differ ({unit_a} vs {unit_b})", file=sys.stderr)
        return 2
    unit = unit_a or unit_b
    sa, sb = summary(a), summary(b)
    ratio = sb["median"] / sa["median"] if sa["median"] else float("nan")
    lo, hi = bootstrap_ratio_ci(a, b)
    p = mann_whitney_p(a, b)
    lower_is_better = not args.higher_is_better
    improved = (ratio < 1) if lower_is_better else (ratio > 1)
    significant = p < args.alpha and not (lo <= 1 <= hi)
    meaningful = abs(ratio - 1) >= args.threshold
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
    result = {
        "before": {"name": name_a, **sa, "max_rss_kb": meta_a.get("max_rss_kb")},
        "after": {"name": name_b, **sb, "max_rss_kb": meta_b.get("max_rss_kb")},
        "unit": unit,
        "ratio_median": ratio,
        "change_pct": (ratio - 1) * 100,
        "speedup": (1 / ratio) if ratio and lower_is_better else ratio,
        "ci95_ratio": [lo, hi],
        "mann_whitney_p": p,
        "verdict": verdict,
        "warnings": warnings,
    }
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
        if meta_a.get("max_rss_kb") and meta_b.get("max_rss_kb"):
            print(f"peak RSS: {meta_a['max_rss_kb']:.0f} KB -> {meta_b['max_rss_kb']:.0f} KB")
        print(f"verdict: {verdict}")
        for w in warnings:
            print(f"warning: {w}")
    if args.fail_on_regression and verdict == "regressed":
        return 1
    return 0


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
    run.add_argument("command", nargs=argparse.REMAINDER)
    run.set_defaults(func=cmd_run)

    cmp_ = sub.add_parser("compare", help="compare two runs (JSON from `run`, a JSON list, or one number per line)")
    cmp_.add_argument("before")
    cmp_.add_argument("after")
    cmp_.add_argument("--threshold", type=float, default=0.05, help="smallest relative change that counts (default 0.05 = 5%%)")
    cmp_.add_argument("--alpha", type=float, default=0.05)
    cmp_.add_argument("--higher-is-better", action="store_true", help="for throughput (req/s, ops/s)")
    cmp_.add_argument("--fail-on-regression", action="store_true")
    cmp_.add_argument("--json", action="store_true")
    cmp_.set_defaults(func=cmd_compare)

    args = parser.parse_args()
    if args.cmd == "run" and (args.runs < 1 or args.warmup < 0):
        parser.error("--runs must be >= 1 and --warmup >= 0")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
