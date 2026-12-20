#!/usr/bin/env python3
"""Map the risk areas of a pull request diff before reviewing it.

Stdlib only, read-only. Reads a unified diff and prints, per file, the lines
added and removed and the risk tags that apply (migration, dependency, auth,
CI, config, public API, concurrency, ...), plus change-level signals: source
changed without tests, tests deleted, lockfile without manifest, possible
secrets or debug leftovers in added lines, very large diff.

    git diff --merge-base origin/main | python3 diff_risk.py -
    python3 diff_risk.py --base origin/main [--head HEAD] [--repo .]
    gh pr diff 123 | python3 diff_risk.py - --json
    python3 diff_risk.py change.diff --fail-on high

The output is a map of where to look first, not a verdict.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import PurePosixPath

LEVELS = {"low": 1, "medium": 2, "high": 3}

# tag -> (level, path regex, description)
PATH_TAGS = {
    "migration": ("high", r"(^|/)(migrations?|migrate|db/migrate|alembic|flyway|liquibase|schema)(/|$)|\.sql$|schema\.(rb|prisma|graphql)$", "database schema or data migration"),
    "dependency-manifest": ("medium", r"(^|/)(package\.json|requirements[^/]*\.txt|pyproject\.toml|setup\.(py|cfg)|Pipfile|go\.mod|Cargo\.toml|pom\.xml|build\.gradle(\.kts)?|Gemfile|composer\.json|[^/]+\.csproj|Package\.swift|mix\.exs|pubspec\.yaml)$", "dependency manifest"),
    "lockfile": ("low", r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Pipfile\.lock|uv\.lock|go\.sum|Cargo\.lock|Gemfile\.lock|composer\.lock|packages\.lock\.json|Package\.resolved|gradle\.lockfile|mix\.lock|pubspec\.lock)$", "dependency lockfile"),
    "ci-build": ("high", r"(^|/)(\.github/workflows/|\.gitlab-ci\.yml|Jenkinsfile|\.circleci/|azure-pipelines\.yml|\.buildkite/|Makefile$|Dockerfile|docker-compose[^/]*\.ya?ml$|\.pre-commit-config\.yaml$)", "CI, build or container definition"),
    "infrastructure": ("high", r"\.(tf|tfvars|hcl)$|(^|/)(k8s|kubernetes|helm|charts|deploy|infra|ansible|terraform)(/|$)", "infrastructure or deployment"),
    "auth-security": ("high", r"(^|/|_|-)(auth|authn|authz|login|logout|session|password|passwd|token|jwt|oauth|saml|sso|permission|rbac|acl|policy|crypto|security|secret|csrf|cors)", "authentication, authorization or crypto"),
    "config": ("medium", r"(^|/)(\.env[^/]*|config|settings|conf)(/|\.|$)|\.(ini|toml|ya?ml|properties)$", "configuration"),
    "public-api": ("medium", r"(^|/)(api|openapi|swagger|proto|graphql|routes?|controllers?|handlers?|endpoints?|public|sdk)(/|\.|$)|\.(proto|graphql|avsc)$|openapi\.(ya?ml|json)$", "public API or contract"),
    "money-pii": ("high", r"(^|/|_|-)(payment|billing|invoice|checkout|charge|refund|wallet|ledger|price|tax|gdpr|pii|personal|customer)", "money or personal data"),
    "generated-vendored": ("low", r"(^|/)(vendor|third_party|node_modules|dist|build|generated|gen)/|\.(min\.js|pb\.go|g\.dart)$|_pb2\.py$", "generated or vendored code"),
}

# tag -> (level, added-line regex, description)
CONTENT_TAGS = {
    "possible-secret": ("high", r"(?i)(api[_-]?key|secret|passw(or)?d|private[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]|-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|xox[baprs]-[A-Za-z0-9-]{10,}", "string that looks like a credential"),
    "concurrency": ("medium", r"\b(thread|Thread|goroutine|go func|async |await |Mutex|Lock\(|synchronized|atomic|ConcurrentHashMap|Promise\.all|spawn|channel|chan |select \{|tokio::|rayon)\b", "concurrency or async code"),
    "raw-query-exec": ("high", r"(?i)\b(execute|exec|raw|query|eval|system|popen|subprocess|Runtime\.getRuntime|child_process|shell_exec|os\.system|innerHTML|dangerouslySetInnerHTML|pickle\.loads|yaml\.load\(|unserialize)\b", "query, command, eval, HTML or deserialization sink"),
    "sql-string-building": ("high", r"(?i)(f|\$|@)[\"'`]\s*(SELECT|INSERT|UPDATE|DELETE|MERGE)\b.*\{|[\"'`]\s*(SELECT|INSERT|UPDATE|DELETE|MERGE)\b[^\"'`]*[\"'`]\s*(\+|%|\.format\()|\b(AND|OR|WHERE)\b[^\"'`]*\{[^}]+\}", "SQL built from strings"),
    "error-handling": ("medium", r"(?i)(except\s*:|except Exception|catch\s*\(\s*(Exception|Throwable|e|err|_)?\s*\)\s*\{\s*\}?|rescue\s*(=>|$)|recover\(\)|\.catch\(\s*\(\)\s*=>|_ = err|// ?nolint|# ?noqa|@SuppressWarnings|eslint-disable|type: ?ignore)", "broad catch or suppressed check"),
    "debug-leftover": ("low", r"(?i)(console\.log\(|print\(|println!?\(|System\.out\.print|fmt\.Print|var_dump\(|debugger;|binding\.pry|pdb\.set_trace|breakpoint\(\)|TODO|FIXME|XXX|HACK)", "debug output or TODO left in"),
    "feature-flag": ("low", r"(?i)(feature[_-]?flag|is_enabled\(|isEnabled\(|launchdarkly|unleash|flipper|toggle)", "feature flag"),
}

TEST_RE = re.compile(r"(^|/)(tests?|__tests__|spec|specs|testing|e2e|it)/|(_test|_spec|\.test|\.spec|Test|Tests|IT)\.[A-Za-z]+$|(^|/)test_[^/]+$|(^|/)conftest\.py$")
DOC_RE = re.compile(r"\.(md|rst|txt|adoc)$|(^|/)(docs?|LICENSE|CHANGELOG|AUTHORS)(/|$|\.)", re.I)
SOURCE_EXT = re.compile(r"\.(py|js|jsx|ts|tsx|mjs|cjs|java|kt|kts|scala|cs|go|rs|c|cc|cpp|cxx|h|hpp|php|rb|swift|m|mm|dart|ex|exs|erl|hs|clj|lua|pl|sh|bash|zsh|ps1|sql|vue|svelte)$")

LARGE_DIFF_LINES = 400
LARGE_DIFF_FILES = 25


@dataclass
class FileChange:
    path: str
    old_path: str | None = None
    status: str = "modified"  # added | deleted | renamed | modified | binary
    added: int = 0
    removed: int = 0
    tags: dict[str, str] = field(default_factory=dict)  # tag -> level
    hits: dict[str, list[int]] = field(default_factory=dict)  # content tag -> new-file line numbers
    removed_defs: int = 0

    @property
    def kind(self) -> str:
        if TEST_RE.search(self.path):
            return "test"
        if DOC_RE.search(self.path):
            return "doc"
        if SOURCE_EXT.search(self.path):
            return "source"
        return "other"


def parse_diff(text: str) -> list[FileChange]:
    files: list[FileChange] = []
    cur: FileChange | None = None
    new_line = 0
    old_left = new_left = 0
    awaiting_header = False
    for raw in text.splitlines():
        if raw.startswith("diff --git "):
            m = re.match(r"diff --git a/(.+?) b/(.+)$", raw)
            cur = FileChange(path=m.group(2) if m else raw.split()[-1])
            files.append(cur)
            old_left = new_left = 0
            awaiting_header = True
            continue
        # Header-like lines inside a hunk are ordinary additions/removals.
        in_hunk = old_left > 0 or new_left > 0
        if not in_hunk and raw.startswith("--- "):
            if not awaiting_header:
                cur = FileChange(path="")
                files.append(cur)
            awaiting_header = False
        if cur is None:
            continue
        if raw.startswith("new file mode"):
            cur.status = "added"
        elif raw.startswith("deleted file mode"):
            cur.status = "deleted"
        elif raw.startswith("rename from "):
            cur.status, cur.old_path = "renamed", raw[len("rename from "):]
        elif raw.startswith("rename to "):
            cur.path = raw[len("rename to "):]
        elif raw.startswith("Binary files ") or raw.startswith("GIT binary patch"):
            cur.status = "binary"
        elif not in_hunk and raw.startswith("--- "):
            source = raw[4:].split("\t")[0]
            if source == "/dev/null":
                cur.status = "added"
            elif not cur.path:
                cur.path = re.sub(r"^a/", "", source)
        elif not in_hunk and raw.startswith("+++ "):
            target = raw[4:].split("\t")[0]
            if target == "/dev/null":
                cur.status = "deleted"
            else:
                cur.path = re.sub(r"^b/", "", target)
        elif raw.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))?", raw)
            if m:
                old_left, new_line, new_left = int(m[1] or 1), int(m[2]), int(m[3] or 1)
        elif raw.startswith("+"):
            new_left -= 1
            cur.added += 1
            line = raw[1:]
            for tag, (_, rx, _) in CONTENT_TAGS.items():
                if re.search(rx, line):
                    cur.hits.setdefault(tag, []).append(new_line)
            new_line += 1
        elif raw.startswith("-"):
            old_left -= 1
            cur.removed += 1
            if re.match(r"\s*(public |export |def |func |fn |pub fn |class |interface |type |module\.exports)", raw[1:]):
                cur.removed_defs += 1
        elif raw.startswith(" "):
            old_left -= 1
            new_left -= 1
            new_line += 1
    return [f for f in files if f.path]


def classify(f: FileChange) -> None:
    for tag, (level, rx, _) in PATH_TAGS.items():
        if re.search(rx, f.path, re.I):
            f.tags[tag] = level
    if f.kind == "test":
        for tag in ("possible-secret",):
            if tag in f.hits:
                f.tags[tag] = "medium"
        return
    for tag in f.hits:
        level = CONTENT_TAGS[tag][0]
        if tag == "debug-leftover" and f.kind != "source":
            continue
        f.tags[tag] = level
    if f.removed_defs and ("public-api" in f.tags or f.kind == "source"):
        f.tags["removed-definitions"] = "medium"
    if f.status == "deleted" and f.kind == "source":
        f.tags["deleted-source"] = "medium"
    if "generated-vendored" in f.tags:
        f.tags = {"generated-vendored": "low"}


def change_signals(files: list[FileChange]) -> list[dict]:
    signals = []
    src = [f for f in files if f.kind == "source" and "generated-vendored" not in f.tags]
    tests = [f for f in files if f.kind == "test"]
    churn = sum(f.added + f.removed for f in files)

    def add(level: str, code: str, msg: str, paths: list[str] | None = None) -> None:
        signals.append({"level": level, "signal": code, "message": msg, "paths": paths or []})

    if src and not tests:
        add("high" if sum(f.added for f in src) > 30 else "medium", "no-tests",
            f"{len(src)} source file(s) changed, no test file changed", [f.path for f in src][:10])
    deleted_tests = [f.path for f in tests if f.status == "deleted" or (f.removed > 0 and f.added == 0)]
    if deleted_tests:
        add("high", "tests-removed", "test files deleted or only lines removed", deleted_tests)
    manifests = {str(PurePosixPath(f.path).parent) for f in files if "dependency-manifest" in f.tags}
    locks = {str(PurePosixPath(f.path).parent) for f in files if "lockfile" in f.tags}
    if locks - manifests:
        add("medium", "lockfile-only", "lockfile changed without its manifest: check for unintended upgrades", sorted(locks - manifests))
    if manifests - locks:
        add("low", "manifest-without-lockfile", "manifest changed without a lockfile update (fine if the project has none)", sorted(manifests - locks))
    if churn > LARGE_DIFF_LINES or len(files) > LARGE_DIFF_FILES:
        add("medium", "large-diff", f"{len(files)} files, {churn} changed lines: consider splitting the PR")
    migrations = [f.path for f in files if "migration" in f.tags]
    if migrations and src:
        add("high", "migration-with-code", "schema/data migration ships with code changes: check order of deploy and rollback", migrations)
    return signals


def max_level(levels) -> str:
    best = "none"
    for lv in levels:
        if LEVELS.get(lv, 0) > LEVELS.get(best, 0):
            best = lv
    return best


def git_diff(repo: str, base: str, head: str) -> str:
    cmd = ["git", "-C", repo, "diff", "--no-color", "-M", f"{base}...{head}"]
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        sys.exit(f"git diff failed: {detail.strip()}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("diff", nargs="?", help="unified diff file, or - for stdin")
    ap.add_argument("--base", help="base ref: diff base...head with git instead of reading a file")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--fail-on", choices=["low", "medium", "high"], help="exit 1 if the overall risk reaches this level")
    args = ap.parse_args()

    if args.base:
        text = git_diff(args.repo, args.base, args.head)
    elif args.diff == "-" or (args.diff is None and not sys.stdin.isatty()):
        text = sys.stdin.read()
    elif args.diff:
        with open(args.diff, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    else:
        ap.error("give a diff file, - for stdin, or --base")

    files = parse_diff(text)
    for f in files:
        classify(f)
    signals = change_signals(files)
    overall = max_level([lv for f in files for lv in f.tags.values()] + [s["level"] for s in signals])
    files.sort(key=lambda f: (-LEVELS.get(max_level(f.tags.values()), 0), -(f.added + f.removed), f.path))

    if args.json:
        print(json.dumps({
            "overall_risk": overall,
            "totals": {"files": len(files), "added": sum(f.added for f in files), "removed": sum(f.removed for f in files)},
            "signals": signals,
            "files": [{
                "path": f.path, "old_path": f.old_path, "status": f.status, "kind": f.kind,
                "added": f.added, "removed": f.removed, "risk": max_level(f.tags.values()),
                "tags": f.tags, "lines": {k: v[:20] for k, v in f.hits.items() if k in f.tags},
            } for f in files],
        }, indent=2))
    else:
        print(f"Overall risk: {overall}   files: {len(files)}   +{sum(f.added for f in files)} -{sum(f.removed for f in files)}")
        if signals:
            print("\nChange-level signals:")
            for s in sorted(signals, key=lambda s: -LEVELS[s["level"]]):
                extra = f" ({', '.join(s['paths'][:5])})" if s["paths"] else ""
                print(f"  [{s['level']}] {s['signal']}: {s['message']}{extra}")
        print("\nFiles (riskiest first):")
        for f in files:
            risk = max_level(f.tags.values())
            name = f"{f.old_path} -> {f.path}" if f.old_path else f.path
            print(f"  [{risk}] {name}  {f.status}, {f.kind}, +{f.added} -{f.removed}")
            for tag, lv in sorted(f.tags.items(), key=lambda t: -LEVELS[t[1]]):
                desc = (PATH_TAGS.get(tag) or CONTENT_TAGS.get(tag) or ("", "", tag.replace("-", " ")))[2]
                lines = f.hits.get(tag)
                where = f" at lines {', '.join(map(str, lines[:8]))}" if lines else ""
                print(f"      {tag} ({lv}): {desc}{where}")
        print("\nThis is a map of where to look first, not a verdict.")

    if args.fail_on and LEVELS.get(overall, 0) >= LEVELS[args.fail_on]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
