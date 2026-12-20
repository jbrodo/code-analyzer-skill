#!/usr/bin/env python3
"""Scan a codebase for hard-coded secrets and common insecure settings.

Standard library only; reads files as text and never executes project code,
never contacts a provider and never prints a secret in full (values are
masked to their first 4 characters and their length). Results are leads:
triage each one with references/secret-patterns.md and
references/insecure-config.md.

Usage:
    python3 scan_secrets.py [PATH] [--history] [--json] [--include-tests]
                            [--no-config] [--min-entropy F] [--fail-on-findings]
                            [--max-files N]

Files: inside a git work tree, tracked and untracked-but-not-ignored files
(`git ls-files`); otherwise a directory walk that skips vendored and build
folders. Test, fixture and example paths are skipped unless --include-tests.
--history also scans every added line of every commit on all refs
(`git log -p --all`), reporting the commit where a value first appeared.

Insecure-setting rules are not applied to documentation files (.md, .rst,
.txt, .adoc, .html); secret rules are.

Suppress a reviewed false positive with a comment containing
`scan-secrets: allow` on the same line.

Exit code: 0, or 1 with --fail-on-findings when anything is reported,
2 on usage errors.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", "out", "target", ".venv",
    "venv", "env", "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", ".gradle",
    ".idea", ".vscode", "bower_components", ".next", ".nuxt", "coverage", "Pods",
    ".terraform",
}
SKIP_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf", ".zip", ".gz", ".tgz",
    ".jar", ".war", ".class", ".so", ".dll", ".dylib", ".exe", ".bin", ".woff",
    ".woff2", ".ttf", ".eot", ".mp3", ".mp4", ".mov", ".lock", ".min.js", ".map",
    ".svg",
}
SKIP_NAMES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
              "Cargo.lock", "go.sum", "composer.lock", "Gemfile.lock"}
TEST_RE = re.compile(r"(^|/)(tests?|spec|specs|__tests__|fixtures?|testdata|examples?|samples?|mocks?)(/|$)"
                     r"|(^|/)[^/]*(_test|\.test|\.spec|_spec|Test|Tests)\.[a-z]+$", re.I)
MAX_FILE_BYTES = 1_000_000
DOC_SUFFIXES = (".md", ".rst", ".txt", ".adoc", ".html")
ALLOW_PRAGMA = "scan-secrets: allow"

# (rule id, description, severity, regex). The value to mask is group "v" if
# present, else the whole match.
PROVIDER_RULES = [
    ("aws-access-key-id", "AWS access key id", "high",
     r"\b(?P<v>(?:AKIA|ASIA)[0-9A-Z]{16})\b"),
    ("aws-secret-access-key", "AWS secret access key", "critical",
     r"(?i)aws.{0,20}?(?:secret|sk).{0,20}?['\"=:\s]\s*['\"]?(?P<v>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+])"),
    ("github-token", "GitHub token", "critical",
     r"\b(?P<v>gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b"),
    ("gitlab-token", "GitLab token", "critical", r"\b(?P<v>gl(?:pat|dt|rt)-[A-Za-z0-9_\-]{20,})\b"),
    ("slack-token", "Slack token", "critical", r"\b(?P<v>xox[abposr]-[A-Za-z0-9-]{10,})\b"),
    ("slack-webhook", "Slack webhook URL", "high",
     r"(?P<v>https://hooks\.slack\.com/services/T[A-Za-z0-9]+/B[A-Za-z0-9]+/[A-Za-z0-9]+)"),
    ("stripe-secret-key", "Stripe secret or restricted key", "critical",
     r"\b(?P<v>(?:sk|rk)_live_[A-Za-z0-9]{16,})\b"),
    ("stripe-test-key", "Stripe test secret key", "high", r"\b(?P<v>sk_test_[A-Za-z0-9]{16,})\b"),
    ("google-api-key", "Google API key", "high", r"\b(?P<v>AIza[0-9A-Za-z_\-]{35})(?![0-9A-Za-z_\-])"),
    ("llm-api-key", "OpenAI/Anthropic-style API key", "critical",
     r"\b(?P<v>sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{32,})\b"),
    ("sendgrid-key", "SendGrid API key", "critical",
     r"\b(?P<v>SG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,})\b"),
    ("npm-token", "npm token", "critical", r"\b(?P<v>npm_[A-Za-z0-9]{36})\b"),
    ("pypi-token", "PyPI token", "critical", r"\b(?P<v>pypi-[A-Za-z0-9_\-]{50,})\b"),
    ("azure-storage-key", "Azure storage account key", "critical",
     r"(?i)AccountKey=(?P<v>[A-Za-z0-9/+]{80,}={0,2})"),
    ("private-key", "Private key block", "critical",
     r"(?P<v>-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----)"),
    ("jwt", "JSON Web Token", "medium",
     r"\b(?P<v>eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})\b"),
    ("url-credentials", "Credentials in a URL", "high",
     r"\b[a-z][a-z0-9+.\-]{1,20}://[^\s:/@'\"]{1,64}:(?P<v>[^\s:/@'\"]{3,128})@[^\s/'\"]+"),
]

SECRET_NAME = (r"(?:password|passwd|pwd|secret|token|api[_\-]?key|apikey|access[_\-]?key|"
               r"private[_\-]?key|client[_\-]?secret|auth[_\-]?key|credentials?|signing[_\-]?key|"
               r"encryption[_\-]?key|secret[_\-]?key(?:[_\-]?base)?|app[_\-]?key|master[_\-]?key)")
ASSIGNMENT_RE = re.compile(
    r"(?i)(?P<name>[A-Za-z0-9_.\-]*" + SECRET_NAME + r"[A-Za-z0-9_.\-]*)['\"]?\s*"
    r"(?:=|:=|:|=>)\s*(?:[a-z]*\()?\s*(?P<q>['\"`])(?P<v>[^'\"`\s]{8,256})(?P=q)")
ENV_ASSIGNMENT_RE = re.compile(
    r"(?i)^\s*(?:export\s+|ENV\s+|ARG\s+|-\s+)?(?P<name>[A-Z0-9_]*" + SECRET_NAME + r"[A-Z0-9_]*)\s*[=:]\s*(?P<v>[^\s'\"#]{8,256})\s*$")
XML_RE = re.compile(
    r"(?i)<(?P<name>[A-Za-z0-9_.\-]*" + SECRET_NAME + r"[A-Za-z0-9_.\-]*)>(?P<v>[^<\s]{8,256})</")
LITERAL_RE = re.compile(r"['\"`](?P<v>[A-Za-z0-9+/=_\-]{20,256})['\"`]")

PLACEHOLDER_RE = re.compile(
    r"(?i)^(?:changeme|change_me|password\d*|secret|example|sample|dummy|test|testing|fake|"
    r"placeholder|redacted|none|null|undefined|todo|xxx+|\*+|\.+|-+|0+|1234\d*|abc\d*)$"
    r"|your[_\-]|<.*>|\$\{|\$\(|\{\{|%\(|^\$[A-Z_]|^%[A-Z_]+%$|example|xxxx|changeme|replace[_\-]?me"
    r"|^(?:os\.|process\.|env\.|ENV\[|config\.|settings\.|self\.|this\.)")
IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")  # a bare name, likely a variable

# Insecure settings: (rule id, description, severity, CWE, regex)
CONFIG_RULES = [
    ("debug-enabled", "Debug mode enabled", "high", "CWE-489",
     r"(?i)^\s*(?:export\s+)?['\"]?(?:debug|app_debug|flask_debug|django_debug)['\"]?\s*[:=]\s*['\"]?(?:true|1|yes|on)['\"]?\s*,?\s*(?:#.*)?$"),
    ("debug-run", "App started in debug mode", "high", "CWE-489",
     r"\.run\([^)]*debug\s*=\s*True"),
    ("aspnet-development", "ASP.NET environment set to Development", "medium", "CWE-489",
     r"ASPNETCORE_ENVIRONMENT['\"]?\s*[:=]\s*['\"]?Development"),
    ("tls-verify-disabled", "TLS certificate verification disabled", "high", "CWE-295",
     r"verify\s*=\s*False|rejectUnauthorized['\"]?\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED['\"]?\s*[:=]\s*['\"]?0"  # scan-secrets: allow
     r"|InsecureSkipVerify\s*:\s*true|CURLOPT_SSL_VERIFYPEER\s*,\s*(?:false|0)|ServerCertificateValidationCallback\s*[+]?=.*=>\s*true"  # scan-secrets: allow
     r"|(?:^|\s)curl\s+(?:[^|\n]*\s)?(?:-k|--insecure)\b|sslmode=disable|ssl_verify\s*[:=]\s*(?:false|0)"),  # scan-secrets: allow
    ("cors-wildcard", "CORS allows any origin", "medium", "CWE-942",
     r"(?i)Access-Control-Allow-Origin['\"]?\s*[:,]\s*['\"]\*['\"]|CORS_ALLOW_ALL_ORIGINS\s*=\s*True|CORS_ORIGIN_ALLOW_ALL\s*=\s*True"
     r"|allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\]|origin\s*:\s*['\"]\*['\"]|AllowAnyOrigin\(\)|allowedOrigins\(\s*['\"]\*['\"]"),
    ("allowed-hosts-wildcard", "Allowed hosts wildcard", "medium", "CWE-16",
     r"ALLOWED_HOSTS\s*=\s*\[\s*['\"]\*['\"]\s*\]"),
    ("insecure-cookie", "Session or CSRF cookie without Secure/HttpOnly", "medium", "CWE-614",
     r"(?i)(?:SESSION|CSRF)_COOKIE_(?:SECURE|HTTPONLY)\s*=\s*False|httpOnly\s*:\s*false|secure\s*:\s*false"),
    ("csrf-disabled", "CSRF protection disabled", "high", "CWE-352",
     r"csrf\(\)\s*\.\s*disable\(\)|csrf\s*\(\s*\w+\s*->\s*\w+\.disable\(\)\s*\)|WTF_CSRF_ENABLED\s*=\s*False"),
    ("actuator-exposed", "All Spring actuator endpoints exposed", "high", "CWE-215",
     r"management\.endpoints\.web\.exposure\.include\s*[:=]\s*['\"]?\*|include:\s*['\"]\*['\"]"),
    ("privileged-container", "Privileged container or privilege escalation", "high", "CWE-250",
     r"privileged:\s*true|allowPrivilegeEscalation:\s*true|runAsUser:\s*0\b|--privileged\b"),  # scan-secrets: allow
    ("docker-socket", "Docker socket mounted", "critical", "CWE-250",
     r"/var/run/docker\.sock"),
    ("public-bucket", "Public storage ACL", "critical", "CWE-732",
     r"acl\s*=\s*['\"]public-read(?:-write)?['\"]|block_public_acls\s*=\s*false|allow_blob_public_access\s*=\s*true|PublicAccessBlockConfiguration.*false"),  # scan-secrets: allow
    ("open-ingress", "Network rule open to the internet", "high", "CWE-284",
     r"cidr_blocks\s*=\s*\[\s*['\"]0\.0\.0\.0/0['\"]|CidrIp:\s*['\"]?0\.0\.0\.0/0|source_address_prefix\s*=\s*['\"](?:\*|0\.0\.0\.0/0|Internet)['\"]"),
    ("db-public", "Database publicly accessible", "high", "CWE-668",
     r"publicly_accessible\s*=\s*true|PubliclyAccessible:\s*true"),
    ("iam-wildcard", "IAM policy allows all actions", "high", "CWE-269",
     r"['\"]Action['\"]\s*:\s*['\"]\*['\"]|actions\s*=\s*\[\s*['\"]\*['\"]\s*\]|verbs:\s*\[\s*['\"]\*['\"]\s*\]"),
    ("encryption-disabled", "Encryption at rest disabled", "medium", "CWE-311",
     r"storage_encrypted\s*=\s*false|encrypted\s*=\s*false|StorageEncrypted:\s*false"),
    ("gha-pull-request-target", "Workflow runs on pull_request_target (check it does not run PR code)", "high", "CWE-829",
     r"^\s*pull_request_target\s*:|^\s*on:\s*\[?[^#\n]*\bpull_request_target\b"),
    ("gha-untrusted-input", "Untrusted event data interpolated in a workflow", "high", "CWE-78",
     r"\$\{\{\s*github\.(?:event\.(?:issue|pull_request|comment|review|head_commit|commits)[^}]*\.(?:title|body|message|name|ref|label)|head_ref)\s*\}\}"),
    ("directory-listing", "Directory listing enabled", "medium", "CWE-548",
     r"^\s*autoindex\s+on\b|Options\s+[^\n]*\+?Indexes\b"),
]
CONFIG_RULES_NEGATED = {"Options": re.compile(r"-Indexes")}


def shannon(s: str) -> float:
    counts = Counter(s)
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def mask(value: str) -> str:
    if len(value) < 12:
        return f"…({len(value)})"
    return f"{value[:4]}…({len(value)})"


def is_placeholder(value: str) -> bool:
    return bool(PLACEHOLDER_RE.search(value)) or len(set(value)) <= 3


def looks_random(value: str, min_entropy: float) -> bool:
    if re.fullmatch(r"[0-9a-fA-F]+", value):
        return len(value) >= 32 and shannon(value) >= 3.0 and not re.fullmatch(r"[0-9]+", value)
    if re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
        return False  # UUID
    has_digit = any(c.isdigit() for c in value)
    has_alpha = any(c.isalpha() for c in value)
    return has_digit and has_alpha and shannon(value) >= min_entropy


class Scanner:
    def __init__(self, min_entropy: float, config: bool):
        self.min_entropy = min_entropy
        self.config = config
        self.provider = [(rid, d, sev, re.compile(rx)) for rid, d, sev, rx in PROVIDER_RULES]
        self.config_rules = [(rid, d, sev, cwe, re.compile(rx, re.M)) for rid, d, sev, cwe, rx in CONFIG_RULES]

    def scan_line(self, line: str, is_env_file: bool, is_doc: bool = False) -> list[dict]:
        if ALLOW_PRAGMA in line or len(line) > 2000:
            return []
        out: list[dict] = []
        spans: list[tuple[int, int]] = []

        def add(kind, rid, desc, sev, value, start=None, end=None, cwe=None):
            if start is not None and end is not None:
                if any(s <= start < e for s, e in spans):
                    return
                spans.append((start, end))
            item = {"kind": kind, "rule": rid, "description": desc, "severity": sev}
            if value is not None:
                item["value"] = mask(value)
            if cwe:
                item["cwe"] = cwe
            out.append(item)

        for rid, desc, sev, rx in self.provider:
            for m in rx.finditer(line):
                v = m.group("v") if "v" in rx.groupindex else m.group(0)
                if rid in ("aws-access-key-id",) and v.endswith("EXAMPLE"):
                    continue
                if rid == "url-credentials" and is_placeholder(v):
                    continue
                add("secret", rid, desc, sev, v, m.start("v") if "v" in rx.groupindex else m.start(), m.end())
        for rx in ([ENV_ASSIGNMENT_RE] if is_env_file else []) + [ASSIGNMENT_RE, XML_RE]:
            for m in rx.finditer(line):
                v = m.group("v")
                if is_placeholder(v) or (IDENTIFIER_RE.match(v) and "_" in v and v.upper() == v):
                    continue
                if not is_env_file and IDENTIFIER_RE.match(v) and not any(c.isdigit() for c in v) \
                        and (len(v) < 16 or re.fullmatch(r"[a-z]+(?:[_.][a-z]+)+", v)):
                    continue  # probably a variable, field name or word, not a secret
                add("secret", "secret-assignment", f"Literal assigned to '{m.group('name')}'", "high",
                    v, m.start("v"), m.end("v"))
        for m in LITERAL_RE.finditer(line):
            v = m.group("v")
            if not is_placeholder(v) and looks_random(v, self.min_entropy):
                add("secret", "high-entropy", f"High-entropy string (entropy {shannon(v):.1f})", "medium",
                    v, m.start("v"), m.end("v"))
        if self.config and not is_doc:
            for rid, desc, sev, cwe, rx in self.config_rules:
                m = rx.search(line)
                if m and not (rid == "directory-listing" and CONFIG_RULES_NEGATED["Options"].search(line)):
                    add("config", rid, desc, sev, None, cwe=cwe)
        return out


def list_files(root: Path, include_tests: bool, max_files: int) -> list[Path]:
    files: list[Path] = []
    try:
        res = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
                              "--exclude-standard"], capture_output=True, check=True)
        rels = [r for r in res.stdout.decode("utf-8", "replace").split("\0") if r]
        files = [root / r for r in rels]
    except (OSError, subprocess.CalledProcessError):
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            files.extend(Path(dirpath) / f for f in filenames)
    result = []
    for f in sorted(files):
        rel = f.relative_to(root).as_posix()
        if any(part in SKIP_DIRS for part in rel.split("/")[:-1]):
            continue
        if f.name in SKIP_NAMES or any(f.name.endswith(s) for s in SKIP_SUFFIXES):
            continue
        if not include_tests and TEST_RE.search(rel):
            continue
        if f.is_file() and not f.is_symlink():
            result.append(f)
        if len(result) >= max_files:
            break
    return result


def is_env_like(name: str) -> bool:
    return (name.startswith((".env", "Dockerfile", "Containerfile")) or name.endswith(
        (".env", ".properties", ".ini", ".cfg", ".conf", ".sh", ".dockerfile")))


def runtime_user_check(text: str) -> dict | None:
    """Only report evidence from the final stage. Never emit instruction arguments."""
    stage = user_line = 0
    user = None
    for n, line in enumerate(text.splitlines(), 1):
        parts = line.split()
        if len(parts) < 2:
            continue
        if parts[0].upper() == "FROM":
            stage, user = n, None
        elif stage and parts[0].upper() == "USER":
            user = parts[1].split(":")[0]
            user_line = n
    if not stage:
        return None
    if user is None:
        rule, line_no, desc = "docker-user-inherited", stage, "Check inherited base user and runtime overrides"
    elif user in {"0", "root"}:
        rule, line_no, desc = "docker-user-root", user_line, "Final stage explicitly selects root"
    else:
        return None
    return {"kind": "config", "rule": rule, "line": line_no, "severity": "medium",
            "description": desc, "cwe": "CWE-250"}


def scan_files(root: Path, scanner: Scanner, include_tests: bool, max_files: int) -> tuple[list[dict], int]:
    findings = []
    files = list_files(root, include_tests, max_files)
    for f in files:
        try:
            if f.stat().st_size > MAX_FILE_BYTES:
                continue
            data = f.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:8192]:
            continue
        text = data.decode("utf-8", "replace")
        env = is_env_like(f.name)
        doc = f.name.lower().endswith(DOC_SUFFIXES)
        if scanner.config and (f.name.lower().startswith("dockerfile") or f.name.lower().endswith(".dockerfile")):
            check = runtime_user_check(text)
            if check:
                findings.append({**check, "file": f.relative_to(root).as_posix()})
        for n, line in enumerate(text.splitlines(), 1):
            for item in scanner.scan_line(line, env, doc):
                item.update(file=f.relative_to(root).as_posix(), line=n)
                findings.append(item)
    return findings, len(files)


def scan_history(root: Path, scanner: Scanner, include_tests: bool) -> tuple[list[dict], bool]:
    cmd = ["git", "-C", str(root), "log", "-p", "--all", "--reverse", "--no-color", "--no-ext-diff",
           "--format=commit %h %ad", "--date=short", "-U0"]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return [], False
    seen: dict[tuple, dict] = {}
    commit = date = path = ""
    lineno = 0
    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.decode("utf-8", "replace").rstrip("\n")
        if line.startswith("commit "):
            _, commit, date = (line.split(" ", 2) + ["", ""])[:3]
        elif line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            lineno = int(m.group(1)) if m else 0
        elif line.startswith("+") and path:
            name = path.rsplit("/", 1)[-1]
            skip = (not include_tests and TEST_RE.search(path)) or name in SKIP_NAMES \
                or any(name.endswith(s) for s in SKIP_SUFFIXES)
            if not skip:
                for item in scanner.scan_line(line[1:], is_env_like(name)):
                    if item["kind"] != "secret":
                        continue
                    key = (item["rule"], item.get("value"), path)
                    if key not in seen:
                        item.update(file=path, line=lineno, commit=commit, date=date)
                        seen[key] = item
            lineno += 1
    proc.stdout.close()
    complete = proc.wait() == 0
    if complete:
        try:
            shallow = subprocess.run(["git", "-C", str(root), "rev-parse", "--is-shallow-repository"],
                                     capture_output=True, check=True)
            complete = shallow.stdout.strip() == b"false"
        except (OSError, subprocess.CalledProcessError):
            complete = False
    return list(seen.values()), complete


SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--history", action="store_true", help="also scan added lines of every commit")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--include-tests", action="store_true")
    ap.add_argument("--no-config", action="store_true", help="skip insecure-setting rules")
    ap.add_argument("--min-entropy", type=float, default=4.0)
    ap.add_argument("--fail-on-findings", action="store_true")
    ap.add_argument("--max-files", type=int, default=20000)
    args = ap.parse_args()
    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    scanner = Scanner(args.min_entropy, not args.no_config)
    findings, nfiles = scan_files(root, scanner, args.include_tests, args.max_files)
    history, complete = scan_history(root, scanner, args.include_tests) if args.history else ([], True)
    status = "complete" if args.history else "not_requested"
    if not complete:
        status = "incomplete"
        print("History scan incomplete: Git failed or the repository is shallow.", file=sys.stderr)
    findings.sort(key=lambda i: (i["kind"] != "secret", SEV_ORDER[i["severity"]], i["file"], i["line"]))
    history.sort(key=lambda i: (SEV_ORDER[i["severity"]], i["file"], i["line"]))
    if args.json:
        json.dump({"root": str(root), "files_scanned": nfiles, "findings": findings,
                   "history": history, "history_status": status}, sys.stdout, indent=2, ensure_ascii=False)
        print()
    else:
        print(f"Scanned {nfiles} files under {root}"
              + (" (tests and examples skipped; --include-tests to add them)" if not args.include_tests else ""))
        for title, kind in (("Secrets", "secret"), ("Insecure settings", "config")):
            items = [i for i in findings if i["kind"] == kind]
            print(f"\n{title}: {len(items)}")
            for i in items:
                extra = f" value={i['value']}" if "value" in i else f" {i.get('cwe', '')}"
                print(f"  [{i['severity']}] {i['file']}:{i['line']} {i['rule']}: {i['description']}{extra}")
        if args.history:
            print(f"\nSecrets in history (first appearance): {len(history)}")
            for i in history:
                print(f"  [{i['severity']}] {i['commit']} {i['date']} {i['file']}:{i['line']} {i['rule']} value={i['value']}")
        print("\nValues are masked. Triage every item: references/secret-patterns.md, references/insecure-config.md.")
    if not complete:
        return 2
    return 1 if args.fail_on_findings and (findings or history) else 0


if __name__ == "__main__":
    sys.exit(main())
