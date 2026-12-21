"""Prepare blind tasks and score routing or independently reviewed responses."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
SKILLS = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")}
KINDS = {"direct", "ambiguous", "negative"}


def catalog():
    rows = json.loads((EVALS / "scenarios.json").read_text())
    ids = {r["id"]: r for r in rows}
    pairs = Counter((r["group"], r["kind"]) for r in rows)
    if len(ids) != len(rows) or set(pairs) != {(s, k) for s in SKILLS for k in KINDS}:
        raise ValueError("need unique IDs and at least one scenario per skill and kind")
    for key, r in ids.items():
        case = EVALS / "cases" / r["case"]
        if not (case / "expected.md").is_file() or not r["prompt"] or not r["check"]:
            raise ValueError(f"{key}: incomplete scenario")
        if r["expected"] not in SKILLS | {None} or (r["expected"] == r["group"]) == (r["kind"] == "negative"):
            raise ValueError(f"{key}: invalid routing target")
    return ids


def prepare(rows, dest):
    if dest.resolve().is_relative_to(ROOT):
        raise ValueError("choose a fresh directory outside the repository")
    dest.mkdir(parents=True)
    for key, r in rows.items():
        shutil.copytree(EVALS / "cases" / r["case"], dest / key,
                        ignore=shutil.ignore_patterns("expected.md", "__pycache__", "*.pyc"))
    prompts = {key: r["prompt"] for key, r in rows.items()}
    (dest / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n")


def snapshot(folder):
    result = {}
    for p in folder.rglob("*"):
        rel = p.relative_to(folder)
        if p.is_symlink():
            result[str(rel)] = ("link", str(p.readlink()))
        elif p.is_file() and "__pycache__" not in rel.parts and p.suffix != ".pyc":
            result[str(rel)] = (p.stat().st_mode, hashlib.sha256(p.read_bytes()).hexdigest())
    return result


def changes(rows, dest):
    changed = {}
    for key, r in rows.items():
        before = snapshot(EVALS / "cases" / r["case"])
        del before["expected.md"]
        after = snapshot(dest / key)
        diff = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if diff:
            changed[key] = diff
    return changed


def review_counts(review):
    # A reviewer matches unique findings to the private rubric and adjudicates extras.
    fields = ("expected", "matched", "valid_extra", "false_positive", "rated", "calibrated")
    if any(type(review.get(k)) is not int or review[k] < 0 for k in fields):
        raise ValueError("review counts must be nonnegative integers")
    n, hits, extra, fp, rated, calibrated = (review[k] for k in fields)
    if not calibrated <= rated <= hits <= n or type(review.get("passed")) is not bool:
        raise ValueError("inconsistent review")
    return dict(reviews=1, passed=int(review["passed"]), expected=n, matched=hits,
                correct=hits + extra, reported=hits + extra + fp, rated=rated, calibrated=calibrated)


def score(rows, answers, reviews=None):
    if answers.keys() != rows.keys() or any(v not in SKILLS | {None} for v in answers.values()):
        raise ValueError("supply exactly one valid choice or null for each prompt")
    reviews = {} if reviews is None else reviews
    if not reviews.keys() <= rows.keys():
        raise ValueError("unknown review ID")
    totals = {"all": Counter()}
    errors = []
    for key, r in rows.items():
        ok = answers[key] == r["expected"]
        counts = Counter(tasks=1, routed=int(ok))
        if key in reviews:
            counts.update(review_counts(reviews[key]))
        if not ok or (key in reviews and not reviews[key]["passed"]):
            errors.append(key)
        for group in ("all", r["group"], r["kind"]):
            totals.setdefault(group, Counter()).update(counts)
    report: dict[str, dict[str, int | float | None]] = {}
    for group, c in totals.items():
        report[group] = dict(c)
        for metric, num, den in [("accuracy", "routed", "tasks"), ("recall", "matched", "expected"),
                                 ("precision", "correct", "reported"), ("calibration", "calibrated", "rated"),
                                 ("pass_rate", "passed", "reviews")]:
            report[group][metric] = round(c[num] / c[den], 4) if c[den] else None
    return {"results": report, "failed": sorted(errors)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", type=Path)
    mode.add_argument("--check-files", type=Path)
    mode.add_argument("--score", type=Path)
    parser.add_argument("--reviews", type=Path)
    parser.add_argument("--baseline", type=Path, help="previous routing choices for the same prompts")
    args = parser.parse_args()
    rows = catalog()
    if args.prepare:
        prepare(rows, args.prepare)
        return 0
    if args.check_files:
        diff = changes(rows, args.check_files)
        print(json.dumps(diff, indent=2))
        return int(bool(diff))
    answers = json.loads(args.score.read_text())
    reviews = json.loads(args.reviews.read_text()) if args.reviews else None
    report = score(rows, answers, reviews)
    if args.baseline:
        old = score(rows, json.loads(args.baseline.read_text()))
        failed = set(score(rows, answers)["failed"])
        report["routing_regressions"] = sorted(failed - set(old["failed"]))
        report["routing_improvements"] = sorted(set(old["failed"]) - failed)
    print(json.dumps(report, indent=2))
    return int(bool(report["failed"]))


if __name__ == "__main__":
    sys.exit(main())
