#!/usr/bin/env python3
"""Inventory the dependencies of a codebase and flag supply-chain risks.

Reads manifests, lock files, CI workflows and Dockerfiles; never executes
project code and never installs anything. Standard library only.

Reports, with file:line:
  - floating versions (`*`, `latest`, branches, dynamic Gradle/Maven versions)
  - version ranges in manifests, and manifests with no lock file
  - dependencies fetched from git, URLs or local paths, without a fixed commit
  - registry configuration that allows dependency confusion or plain HTTP
  - names one edit away from a popular package (possible typosquats)
  - packages with install scripts (from package-lock.json)
  - GitHub Actions not pinned to a commit SHA, Docker images not pinned to a
    digest, and `curl | sh` style installs

With --osv it also sends the exact package versions found in lock files (names
and versions only, never code) to the public OSV database (https://osv.dev) and
lists known vulnerability ids. That is the only network access, and it is off
by default.

Usage:
    python3 supply_chain_scan.py [PATH] [--json] [--osv] [--fail-on LEVEL]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build", "out",
    "target", "bin", "obj", ".venv", "venv", "env", "__pycache__", ".tox",
    ".mypy_cache", ".pytest_cache", ".gradle", ".idea", "Pods", ".next",
    ".nuxt", "coverage", ".terraform", "third_party",
}
LEVELS = ["info", "low", "medium", "high", "critical"]

# Popular package names per ecosystem, used only for the typosquat heuristic.
POPULAR = {
    "npm": """react react-dom preact vue angular svelte next nuxt express koa fastify
        lodash underscore color colors axios request node-fetch moment dayjs date-fns chalk commander
        yargs debug dotenv uuid jsonwebtoken bcrypt bcryptjs mongoose mongodb mysql mysql2
        pg redis ioredis socket.io ws webpack vite rollup esbuild babel-core typescript
        eslint prettier jest mocha chai sinon cross-env rimraf glob minimist async bluebird
        core-js tslib rxjs jquery bootstrap classnames prop-types styled-components
        electron puppeteer playwright sharp multer cors body-parser cookie-parser helmet
        passport nodemailer winston pino morgan semver inquirer ora nodemon zod yup
        graphql apollo-server prisma sequelize typeorm knex""",
    "PyPI": """requests urllib3 numpy pandas scipy matplotlib django flask fastapi
        sqlalchemy pydantic boto boto3 botocore pyyaml setuptools wheel pip six certifi idna
        charset-normalizer cryptography pyjwt jinja2 click pytest tox black ruff ty mypy
        pillow scikit-learn tensorflow torch keras opencv-python beautifulsoup4 lxml
        selenium celery redis psycopg2 psycopg2-binary pymongo httpx aiohttp uvicorn
        gunicorn python-dateutil pytz tqdm rich typer paramiko colorama attr attrs
        packaging docker openai anthropic langchain transformers""",
    "crates.io": """serde serde_json tokio rand clap regex reqwest hyper anyhow
        thiserror log env_logger tracing chrono futures syn quote proc-macro2 itertools
        lazy_static once_cell bytes uuid base64 axum actix-web diesel sqlx""",
    "RubyGems": """rails rack rake bundler nokogiri devise puma sidekiq rspec
        activesupport activerecord json pg redis faraday httparty thor rubocop""",
    "Packagist": """laravel/framework symfony/console guzzlehttp/guzzle monolog/monolog
        phpunit/phpunit doctrine/orm twig/twig""",
}
POPULAR = {eco: set(names.split()) for eco, names in POPULAR.items()}

NPM_LOCKS = ["package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock"]
PY_LOCKS = ["poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock"]


class Scan:
    def __init__(self, root: Path):
        self.root = root
        self.findings: list[dict] = []
        self.packages: dict[tuple[str, str, str], str] = {}  # (eco, name, version) -> where
        self.manifests: list[str] = []

    def rel(self, p: Path) -> str:
        return p.relative_to(self.root).as_posix()

    def add(self, kind, severity, path, line, message, package=None):
        self.findings.append({
            "kind": kind, "severity": severity, "where": f"{self.rel(path)}:{line}",
            "package": package, "message": message,
        })

    def pkg(self, eco, name, version, path):
        if name and version:
            self.packages.setdefault((eco, name, version), self.rel(path))


def line_of(text: str, needle: str, start: int = 0) -> int:
    idx = text.find(needle, start)
    return text.count("\n", 0, idx) + 1 if idx >= 0 else 1


def ancestors(path: Path, root: Path) -> list[Path]:
    """The folder of path and its parents up to root (workspaces keep one lock file at the top)."""
    out = []
    for d in [path.parent, *path.parent.parents]:
        out.append(d)
        if d == root:
            break
    return out


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def damerau1(a: str, b: str) -> bool:
    """True when a and b are at Damerau-Levenshtein distance exactly 1."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    if len(a) > len(b):
        a, b = b, a
    for i in range(len(b)):
        if b[:i] + b[i + 1:] == a:
            return True
    return False


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.lower())


def typosquat(scan: Scan, eco: str, name: str, path: Path, line: int):
    popular = POPULAR.get(eco)
    if not popular:
        return
    n = normalize(name.split("/")[-1] if eco == "npm" and name.startswith("@") else name)
    if n in popular or name in popular:
        return
    for p in sorted(popular):
        pn = normalize(p)
        if len(pn) < 5:  # short names (pg, ws, six) collide with too many real packages
            continue
        if damerau1(n, pn) or (n != pn and n.replace("-", "") == pn.replace("-", "")):
            scan.add("possible-typosquat", "high", path, line,
                     f"'{name}' is one edit away from the popular package '{p}': check it is the intended package", name)
            return


# ---------------------------------------------------------------- npm

NPM_FLOATING = re.compile(r"^(\*|x|latest|next|)$|^>=?\s*\d|^\d+\.x|\|\|", re.I)


def scan_package_json(scan: Scan, path: Path):
    text = read(path)
    try:
        data = json.loads(text)
    except ValueError:
        return
    scan.manifests.append(scan.rel(path))
    has_lock = any((d / l).exists() for d in ancestors(path, scan.root) for l in NPM_LOCKS)
    if not has_lock:
        scan.add("missing-lockfile", "medium", path, 1,
                 "no npm/yarn/pnpm/bun lock file: transitive versions change on every install")
    for hook in ("preinstall", "install", "postinstall", "prepare"):
        cmd = (data.get("scripts") or {}).get(hook)
        if cmd:
            scan.add("lifecycle-script", "info", path, line_of(text, f'"{hook}"'),
                     f"project runs a '{hook}' script on install: {cmd[:80]}")
    for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        deps = data.get(section) or {}
        sec_pos = text.find(f'"{section}"')
        for name, spec in deps.items():
            if not isinstance(spec, str):
                continue
            line = line_of(text, f'"{name}"', max(sec_pos, 0))
            typosquat(scan, "npm", name, path, line)
            s = spec.strip()
            if re.match(r"^(git\+|git:|github:|gitlab:|bitbucket:|https?:)|^[\w.-]+/[\w.-]+(#.*)?$", s):
                pinned = re.search(r"#[0-9a-f]{40}$", s)
                if s.startswith("http:"):
                    scan.add("insecure-source", "high", path, line, f"'{name}' downloaded over plain HTTP: {s}", name)
                elif not pinned:
                    scan.add("vcs-unpinned", "medium", path, line,
                             f"'{name}' comes from git/URL without a full commit SHA: {s}", name)
            elif s.startswith(("file:", "link:", "workspace:", "npm:")):
                continue
            elif section != "peerDependencies" and NPM_FLOATING.search(s):
                scan.add("floating-version", "medium", path, line, f"'{name}' accepts any new version: \"{s}\"", name)
            elif section != "peerDependencies" and re.match(r"^[\^~]", s) and not has_lock:
                scan.add("version-range", "low", path, line, f"'{name}' uses a range \"{s}\" and nothing locks it", name)


def scan_package_lock(scan: Scan, path: Path):
    text = read(path)
    try:
        data = json.loads(text)
    except ValueError:
        return
    packages = data.get("packages")
    if packages is None:  # lockfile v1
        def walk(deps):
            for name, info in (deps or {}).items():
                scan.pkg("npm", name, info.get("version"), path)
                walk(info.get("dependencies"))
        walk(data.get("dependencies"))
        return
    for key, info in packages.items():
        if not key:
            continue
        name = info.get("name") or key.split("node_modules/")[-1]
        scan.pkg("npm", name, info.get("version"), path)
        resolved = info.get("resolved", "")
        if info.get("hasInstallScript"):
            scan.add("install-script", "info", path, line_of(text, f'"{key}"'),
                     f"'{name}@{info.get('version')}' runs an install script: review it or install with --ignore-scripts", name)
        if resolved.startswith("http://"):
            scan.add("insecure-source", "high", path, line_of(text, resolved), f"'{name}' resolved over plain HTTP", name)
        if resolved.startswith("http") and not info.get("integrity"):
            scan.add("missing-integrity", "medium", path, line_of(text, f'"{key}"'), f"'{name}' has no integrity hash", name)


def scan_npmrc(scan: Scan, path: Path):
    for i, line in enumerate(read(path).splitlines(), 1):
        if re.match(r"\s*(@[\w-]+:)?registry\s*=\s*http://", line):
            scan.add("insecure-source", "high", path, i, f"registry over plain HTTP: {line.strip()}")
        if re.match(r"\s*strict-ssl\s*=\s*false", line):
            scan.add("insecure-source", "high", path, i, "strict-ssl=false disables TLS verification")
        if re.search(r"_authToken\s*=\s*[^$\s]", line):
            scan.add("committed-secret", "critical", path, i, "registry token committed in .npmrc")


# ---------------------------------------------------------------- Python

PY_REQ = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*(.*)$")


def py_spec_finding(scan, path, line, name, spec, has_lock):
    spec = spec.split(";")[0].strip()
    if re.match(r"^===?\s*[\w.!+-]+$", spec) and "*" not in spec:
        return True
    if not spec:
        sev, msg = ("low", "has no version constraint (only the lock file fixes it)") if has_lock else (
            "medium", "has no version constraint and nothing locks it")
        scan.add("floating-version" if not has_lock else "version-range", sev, path, line, f"'{name}' {msg}", name)
    elif re.match(r"^>=?[^,<]*$", spec) and not has_lock:
        scan.add("floating-version", "medium", path, line, f"'{name}' has no upper bound '{spec}' and nothing locks it", name)
    elif not has_lock:
        scan.add("version-range", "low", path, line, f"'{name}' uses a range '{spec}' and nothing locks it", name)
    return False


def scan_requirements(scan: Scan, path: Path):
    text = read(path)
    scan.manifests.append(scan.rel(path))
    has_lock = "--hash" in text or any((path.parent / l).exists() for l in PY_LOCKS)
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.split(" #")[0].strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("--extra-index-url"):
            scan.add("dependency-confusion", "high", path, i,
                     "--extra-index-url: pip picks the highest version from ANY index, so a public package with an internal name wins. Use --index-url with a proxy that serves both")
            continue
        if re.match(r"--(index-url|trusted-host|find-links|-i\b)|-i\s", line):
            if "http://" in line or line.startswith("--trusted-host"):
                scan.add("insecure-source", "high", path, i, f"insecure package source: {line}")
            continue
        if line.startswith(("-r", "-c", "--requirement", "--constraint")):
            continue
        if line.startswith("-e") or re.match(r"^(git\+|https?:|file:)", line) or " @ " in line:
            if line.startswith("http://") or "http://" in line:
                scan.add("insecure-source", "high", path, i, f"dependency over plain HTTP: {line}")
            elif not re.search(r"@[0-9a-f]{40}", line) and not re.search(r"#sha256=", line):
                scan.add("vcs-unpinned", "medium", path, i, f"git/URL dependency without a full commit SHA: {line}")
            continue
        m = PY_REQ.match(line.split("\\")[0])
        if not m:
            continue
        name, spec = m.group(1), m.group(3).split("--hash")[0].strip()
        typosquat(scan, "PyPI", name, path, i)
        if py_spec_finding(scan, path, i, name, spec, has_lock):
            scan.pkg("PyPI", normalize(name), re.sub(r"^===?\s*", "", spec.split(";")[0].strip()), path)


def toml_load(path: Path):
    if tomllib is None:
        return None
    try:
        return tomllib.loads(read(path))
    except (tomllib.TOMLDecodeError, ValueError):
        return None


def scan_pyproject(scan: Scan, path: Path):
    data = toml_load(path)
    if data is None:
        return
    text = read(path)
    scan.manifests.append(scan.rel(path))
    has_lock = any((path.parent / l).exists() for l in PY_LOCKS)
    specs = list((data.get("project") or {}).get("dependencies") or [])
    for group in ((data.get("project") or {}).get("optional-dependencies") or {}).values():
        specs += group
    for s in specs:
        m = PY_REQ.match(s)
        if m:
            line = line_of(text, s)
            typosquat(scan, "PyPI", m.group(1), path, line)
            if " @ " in s and not re.search(r"@[0-9a-f]{40}", s):
                scan.add("vcs-unpinned", "medium", path, line, f"direct URL dependency without a commit SHA: {s}")
    poetry = ((data.get("tool") or {}).get("poetry") or {}).get("dependencies") or {}
    for name, spec in poetry.items():
        if name == "python":
            continue
        line = line_of(text, f"{name} =") if f"{name} =" in text else line_of(text, name)
        typosquat(scan, "PyPI", name, path, line)
        if spec == "*":
            scan.add("floating-version", "low" if has_lock else "medium", path, line, f"'{name}' = \"*\"", name)
        if isinstance(spec, dict) and spec.get("git") and not spec.get("rev"):
            scan.add("vcs-unpinned", "medium", path, line, f"'{name}' from git without rev", name)
    if specs and not has_lock and (path.parent / "setup.py").exists() is False and not (data.get("build-system")):
        scan.add("missing-lockfile", "low", path, 1, "application with no lock file (poetry.lock, uv.lock, pdm.lock or hashed requirements)")
    for src in ((data.get("tool") or {}).get("poetry") or {}).get("source") or []:
        if str(src.get("url", "")).startswith("http://"):
            scan.add("insecure-source", "high", path, line_of(text, src["url"]), f"package source over HTTP: {src['url']}")
        if src.get("priority") in ("supplemental", "secondary") or src.get("secondary"):
            scan.add("dependency-confusion", "medium", path, line_of(text, str(src.get("name"))),
                     f"source '{src.get('name')}' is searched in addition to PyPI: pin internal packages to it with source = \"{src.get('name')}\"")


def scan_toml_lock(scan: Scan, path: Path, eco: str):
    data = toml_load(path)
    if data is None:
        return
    for p in data.get("package") or []:
        name = p.get("name")
        scan.pkg(eco, normalize(name) if eco == "PyPI" else name, p.get("version"), path)


def scan_pipfile_lock(scan: Scan, path: Path):
    try:
        data = json.loads(read(path))
    except ValueError:
        return
    for section in ("default", "develop"):
        for name, info in (data.get(section) or {}).items():
            v = str(info.get("version", "")).lstrip("=")
            scan.pkg("PyPI", normalize(name), v, path)


# ---------------------------------------------------------------- other ecosystems

def scan_go_mod(scan: Scan, path: Path):
    text = read(path)
    scan.manifests.append(scan.rel(path))
    if not (path.parent / "go.sum").exists() and "require" in text:
        scan.add("missing-lockfile", "medium", path, 1, "go.sum is missing: module checksums are not verified")
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"\s*(?:require\s+)?([\w.\-]+\.[\w.\-/]+)\s+(v[\w.\-+]+)", line)
        if m and not line.strip().startswith(("module", "replace", "go ")):
            scan.pkg("Go", m.group(1), m.group(2), path)
        r = re.match(r"\s*(?:replace\s+)?(\S+)(?:\s+\S+)?\s+=>\s+(\S+)(?:\s+(\S+))?", line)
        if r:
            scan.add("replaced-module", "info" if r.group(2).startswith((".", "/")) else "medium", path, i,
                     f"module {r.group(1)} is replaced by {r.group(2)} {r.group(3) or ''}: review the fork or local copy".strip())


def scan_cargo(scan: Scan, path: Path):
    data = toml_load(path)
    if data is None:
        return
    text = read(path)
    scan.manifests.append(scan.rel(path))
    is_bin = (path.parent / "src" / "main.rs").exists() or "bin" in data
    lock = any((d / "Cargo.lock").exists() for d in ancestors(path, scan.root))
    if is_bin and not lock:
        scan.add("missing-lockfile", "medium", path, 1, "binary crate without a committed Cargo.lock")
    for section in ("dependencies", "dev-dependencies", "build-dependencies"):
        for name, spec in (data.get(section) or {}).items():
            line = line_of(text, f"{name} =") if f"{name} =" in text else line_of(text, name)
            typosquat(scan, "crates.io", name, path, line)
            version = spec if isinstance(spec, str) else (spec or {}).get("version")
            if version == "*":
                scan.add("floating-version", "medium", path, line, f"'{name}' = \"*\"", name)
            if isinstance(spec, dict) and spec.get("git") and not spec.get("rev"):
                scan.add("vcs-unpinned", "medium", path, line, f"'{name}' from git without rev (branch/tag can move)", name)


def scan_gemfile(scan: Scan, path: Path):
    text = read(path)
    scan.manifests.append(scan.rel(path))
    sources = 0
    if not (path.parent / "Gemfile.lock").exists():
        scan.add("missing-lockfile", "medium", path, 1, "Gemfile.lock is missing")
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("source ") and "do" not in s:
            sources += 1
            if "http://" in s:
                scan.add("insecure-source", "high", path, i, f"gem source over HTTP: {s}")
            if sources > 1:
                scan.add("dependency-confusion", "high", path, i,
                         "more than one global gem source: use a `source ... do` block for private gems")
        m = re.match(r"gem\s+['\"]([^'\"]+)['\"](.*)", s)
        if m:
            typosquat(scan, "RubyGems", m.group(1), path, i)
            rest = m.group(2)
            if re.search(r"(git|github):", rest) and not re.search(r"ref:\s*['\"][0-9a-f]{40}", rest):
                scan.add("vcs-unpinned", "medium", path, i, f"gem '{m.group(1)}' from git without a commit ref", m.group(1))


def scan_gemfile_lock(scan: Scan, path: Path):
    in_specs = False
    for line in read(path).splitlines():
        if line.strip() == "specs:":
            in_specs = True
            continue
        m = re.match(r"^    ([\w.\-]+) \(([\w.\-]+)\)$", line)
        if in_specs and m:
            scan.pkg("RubyGems", m.group(1), m.group(2), path)


def scan_composer(scan: Scan, path: Path):
    text = read(path)
    try:
        data = json.loads(text)
    except ValueError:
        return
    scan.manifests.append(scan.rel(path))
    if not (path.parent / "composer.lock").exists() and data.get("type") != "library":
        scan.add("missing-lockfile", "medium", path, 1, "composer.lock is missing")
    for section in ("require", "require-dev"):
        for name, spec in (data.get(section) or {}).items():
            if "/" not in name:
                continue
            line = line_of(text, f'"{name}"')
            typosquat(scan, "Packagist", name, path, line)
            if spec.strip() == "*" or spec.startswith("dev-"):
                scan.add("floating-version", "medium", path, line, f"'{name}' accepts any version: \"{spec}\"", name)
    for repo in data.get("repositories") or []:
        if isinstance(repo, dict) and str(repo.get("url", "")).startswith("http://"):
            scan.add("insecure-source", "high", path, line_of(text, repo["url"]), f"repository over HTTP: {repo['url']}")
    if (data.get("config") or {}).get("secure-http") is False:
        scan.add("insecure-source", "high", path, line_of(text, "secure-http"), "secure-http is disabled")


def scan_composer_lock(scan: Scan, path: Path):
    try:
        data = json.loads(read(path))
    except ValueError:
        return
    for p in (data.get("packages") or []) + (data.get("packages-dev") or []):
        scan.pkg("Packagist", p.get("name"), str(p.get("version", "")).lstrip("v"), path)


def scan_pom(scan: Scan, path: Path):
    text = read(path)
    scan.manifests.append(scan.rel(path))
    for m in re.finditer(r"<version>\s*([^<]+?)\s*</version>", text):
        v, line = m.group(1), text.count("\n", 0, m.start()) + 1
        if v in ("LATEST", "RELEASE") or re.match(r"^[\[(].*,\s*[\])]$", v):
            scan.add("floating-version", "medium", path, line, f"dynamic Maven version '{v}'")
        elif v.endswith("-SNAPSHOT"):
            scan.add("floating-version", "low", path, line, f"SNAPSHOT dependency '{v}' changes without a version bump")
    for m in re.finditer(r"<url>\s*(http://[^<]+)</url>", text):
        scan.add("insecure-source", "high", path, text.count("\n", 0, m.start()) + 1, f"repository over HTTP: {m.group(1)}")


def scan_gradle(scan: Scan, path: Path):
    text = read(path)
    scan.manifests.append(scan.rel(path))
    for i, line in enumerate(text.splitlines(), 1):
        if re.search(r"['\"][\w.\-]+:[\w.\-]+:[^'\"]*(\+|latest\.\w+)['\"]", line):
            scan.add("floating-version", "medium", path, i, f"dynamic Gradle version: {line.strip()}")
        elif re.search(r"['\"][\w.\-]+:[\w.\-]+:[^'\"]*-SNAPSHOT['\"]", line):
            scan.add("floating-version", "low", path, i, f"SNAPSHOT dependency: {line.strip()}")
        if re.search(r"url\s*[=(]?\s*(uri\()?['\"]http://", line) or "allowInsecureProtocol = true" in line:
            scan.add("insecure-source", "high", path, i, f"repository over HTTP: {line.strip()}")


def scan_csproj(scan: Scan, path: Path):
    text = read(path)
    scan.manifests.append(scan.rel(path))
    for m in re.finditer(r"<PackageReference\s+Include=\"([^\"]+)\"\s+Version=\"([^\"]+)\"", text):
        name, v = m.groups()
        line = text.count("\n", 0, m.start()) + 1
        if "*" in v or re.match(r"^[\[(].*,\s*[\])]$", v):
            scan.add("floating-version", "medium", path, line, f"'{name}' uses floating version '{v}'", name)
        else:
            scan.pkg("NuGet", name, v, path)


def scan_nuget_config(scan: Scan, path: Path):
    text = read(path)
    sources = re.findall(r"<add\s+key=\"[^\"]+\"\s+value=\"([^\"]+)\"", text)
    if len(sources) > 1 and "packageSourceMapping" not in text:
        scan.add("dependency-confusion", "high", path, 1,
                 f"{len(sources)} package sources without <packageSourceMapping>: any source can serve any package id")
    for s in sources:
        if s.startswith("http://"):
            scan.add("insecure-source", "high", path, line_of(text, s), f"package source over HTTP: {s}")


# ---------------------------------------------------------------- CI and containers

CURL_PIPE = re.compile(r"\b(curl|wget)\b[^|\n]*\|\s*(sudo\s+)?(ba|z)?sh\b|\biex\s*\(\s*(New-Object|iwr|Invoke-WebRequest)", re.I)


def scan_workflow(scan: Scan, path: Path):
    text = read(path)
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"\s*-?\s*uses:\s*['\"]?([^'\"\s#]+)", line)
        if m:
            ref = m.group(1)
            if ref.startswith("./"):
                continue
            if ref.startswith("docker://"):
                if "@sha256:" not in ref:
                    scan.add("unpinned-image", "medium", path, i, f"container action without digest: {ref}")
                continue
            target, _, version = ref.partition("@")
            if not re.fullmatch(r"[0-9a-f]{40}", version):
                first_party = target.split("/")[0] in ("actions", "github")
                scan.add("unpinned-action", "low" if first_party else "medium", path, i,
                         f"action '{ref}' is pinned to a movable tag or branch, not a commit SHA", target)
        if CURL_PIPE.search(line):
            scan.add("remote-script", "medium", path, i, f"downloads and runs a script without verifying it: {line.strip()[:100]}")
    if re.search(r"^\s*pull_request_target\s*:", text, re.M) and re.search(r"github\.event\.pull_request\.head\.(sha|ref)", text):
        scan.add("pwn-request", "high", path, line_of(text, "pull_request_target"),
                 "pull_request_target checks out the PR head: untrusted code runs with secrets and a write token")


def scan_dockerfile(scan: Scan, path: Path):
    stages = set()
    for i, line in enumerate(read(path).splitlines(), 1):
        m = re.match(r"\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", line, re.I)
        if m:
            image = m.group(1)
            if m.group(2):
                stages.add(m.group(2).lower())
            if image.lower() in stages or image == "scratch" or "$" in image:
                continue
            if "@sha256:" not in image:
                tag = image.rsplit(":", 1)[1] if ":" in image.split("/")[-1] else ""
                sev = "medium" if tag in ("", "latest") else "low"
                scan.add("unpinned-image", sev, path, i,
                         f"base image '{image}' " + ("has no tag (means latest)" if not tag else f"uses tag '{tag}' without a digest"))
        if CURL_PIPE.search(line):
            scan.add("remote-script", "medium", path, i, f"downloads and runs a script without verifying it: {line.strip()[:100]}")
        if re.match(r"\s*ADD\s+https?://", line, re.I):
            scan.add("remote-script", "low", path, i, "ADD from a URL: no checksum (use ADD --checksum or curl + sha256sum)")


def scan_shell(scan: Scan, path: Path):
    for i, line in enumerate(read(path).splitlines(), 1):
        if CURL_PIPE.search(line):
            scan.add("remote-script", "medium", path, i, f"downloads and runs a script without verifying it: {line.strip()[:100]}")


# ---------------------------------------------------------------- OSV

def query_osv(packages: dict) -> dict:
    keys = sorted(packages)
    out = {}
    for start in range(0, len(keys), 500):
        batch = keys[start:start + 500]
        body = json.dumps({"queries": [{"package": {"ecosystem": e, "name": n}, "version": v} for e, n, v in batch]}).encode()
        req = urllib.request.Request("https://api.osv.dev/v1/querybatch", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            results = json.load(resp).get("results", [])
        for key, res in zip(batch, results):
            ids = [v["id"] for v in res.get("vulns") or []]
            if ids:
                out[key] = ids
    return out


# ---------------------------------------------------------------- driver

FILE_HANDLERS = {
    "package.json": scan_package_json, "package-lock.json": scan_package_lock,
    "npm-shrinkwrap.json": scan_package_lock, ".npmrc": scan_npmrc,
    "pyproject.toml": scan_pyproject, "Pipfile.lock": scan_pipfile_lock,
    "poetry.lock": lambda s, p: scan_toml_lock(s, p, "PyPI"),
    "uv.lock": lambda s, p: scan_toml_lock(s, p, "PyPI"),
    "pdm.lock": lambda s, p: scan_toml_lock(s, p, "PyPI"),
    "Cargo.toml": scan_cargo, "Cargo.lock": lambda s, p: scan_toml_lock(s, p, "crates.io"),
    "go.mod": scan_go_mod, "Gemfile": scan_gemfile, "Gemfile.lock": scan_gemfile_lock,
    "composer.json": scan_composer, "composer.lock": scan_composer_lock,
    "pom.xml": scan_pom, "build.gradle": scan_gradle, "build.gradle.kts": scan_gradle,
    "nuget.config": scan_nuget_config, "NuGet.Config": scan_nuget_config,
}


def handler_for(path: Path):
    name = path.name
    if name in FILE_HANDLERS:
        return FILE_HANDLERS[name]
    if re.match(r"(.*[-_.])?requirements([-_.].*)?\.(txt|in)$", name) or name == "constraints.txt":
        return scan_requirements
    if name.endswith((".csproj", ".fsproj", ".vbproj")) or name == "Directory.Packages.props":
        return scan_csproj
    if path.parent.name == "workflows" and path.parent.parent.name == ".github" and name.endswith((".yml", ".yaml")):
        return scan_workflow
    if name in (".gitlab-ci.yml", "azure-pipelines.yml", "bitbucket-pipelines.yml", "Jenkinsfile"):
        return scan_shell
    if name == "Dockerfile" or name.endswith(".Dockerfile") or name.startswith("Dockerfile."):
        return scan_dockerfile
    if name.endswith((".sh", ".bash")) or name == "Makefile":
        return scan_shell
    return None


def run(root: Path) -> Scan:
    scan = Scan(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for f in sorted(filenames):
            p = Path(dirpath) / f
            h = handler_for(p)
            if h:
                h(scan, p)
    scan.findings.sort(key=lambda f: (-LEVELS.index(f["severity"]), f["kind"], f["where"]))
    return scan


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--osv", action="store_true", help="query osv.dev for locked versions (network)")
    ap.add_argument("--fail-on", choices=LEVELS, help="exit 1 if a finding has this severity or higher")
    args = ap.parse_args()
    root = Path(args.path).resolve()
    scan = run(root)
    vulns, osv_error = {}, None
    if args.osv and scan.packages:
        try:
            vulns = query_osv(scan.packages)
        except OSError as exc:
            osv_error = str(exc)
        for (eco, name, version), ids in sorted(vulns.items()):
            scan.add("known-vulnerability", "high", root / scan.packages[(eco, name, version)], 1,
                     f"{eco} {name}@{version}: {', '.join(ids[:8])}{' …' if len(ids) > 8 else ''} (severity: check each id on osv.dev)", name)
    counts = {lvl: sum(f["severity"] == lvl for f in scan.findings) for lvl in LEVELS}
    if args.json:
        print(json.dumps({
            "root": str(root), "manifests": scan.manifests, "locked_packages": len(scan.packages),
            "counts": counts, "findings": scan.findings, "osv_error": osv_error,
        }, indent=2))
    else:
        print(f"# Supply-chain scan of {root}")
        print(f"manifests: {len(scan.manifests)} · locked packages: {len(scan.packages)} · "
              + " · ".join(f"{lvl}: {counts[lvl]}" for lvl in reversed(LEVELS)))
        if not args.osv:
            print("known vulnerabilities: not checked (run the ecosystem audit tools, or --osv)")
        if osv_error:
            print(f"OSV query failed: {osv_error}")
        current = None
        for f in scan.findings:
            if f["severity"] != current:
                current = f["severity"]
                print(f"\n## {current}")
            print(f"- {f['kind']} · {f['where']} — {f['message']}")
        if not scan.findings:
            print("\nno findings")
    if args.fail_on:
        threshold = LEVELS.index(args.fail_on)
        return 1 if any(LEVELS.index(f["severity"]) >= threshold for f in scan.findings) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
