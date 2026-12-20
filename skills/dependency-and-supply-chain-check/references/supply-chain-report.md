# Supply-chain report and gate

This extends `report-format.md` (same conventions: paths relative to the repository root with line numbers, minimal unified diffs, ordered by severity) with the four families and a gate verdict.

## Default supply-chain gate

Use the project's policy if it has one (audit level in CI, Dependabot/Renovate rules, an allow-list, a security policy) and say so. Otherwise:

| Result | Conditions (any one is enough for FAIL; all must hold for PASS) |
|---|---|
| **FAIL** | a package with `malicious` status or a malicious-package advisory · a confirmed typosquat · a dependency-confusion setup on an internal name that exists (or can be registered) on a public registry · a `critical` or `high` vulnerable dependency that is **reachable** or of unknown reachability in runtime code · a committed registry credential · a registry over plain HTTP · in diff mode: a **new** package with install scripts that nobody reviewed, or a new `pull_request_target` checkout of PR code |
| **PASS WITH CONDITIONS** | no FAIL condition, but: `medium` vulnerabilities, `high` ones shown not reachable or dev-only, `suspicious` packages still open, floating versions or a missing lock file in an application, third-party actions or images not pinned, `curl \| sh` in CI |
| **PASS** | no open vulnerability above `low` in runtime code, every flagged package `trusted`, lock files committed and used in CI, nothing floating |

The gate judges what is in scope: in diff mode, pre-existing items do not fail the gate (list them separately). If known vulnerabilities could not be checked (no network, no tool), the best possible verdict is **PASS WITH CONDITIONS**, with "vulnerabilities not checked" as the condition.

## Template

```markdown
## Summary
<2–4 sentences: scope, gate result, the single most important action.>

**Gate:** FAIL | PASS WITH CONDITIONS | PASS — <conditions that decided it>
**Scope:** <manifests / lock files / workflows covered>   **Mode:** diff | full   **Project type:** application | library | both
**Tools run:** <e.g. supply_chain_scan.py, npm audit 10.x, pip-audit 2.x, or "none: vulnerabilities not checked">   **Gate source:** default | <project policy>

| Family | critical | high | medium | low | Notes |
|---|---|---|---|---|---|
| Vulnerable dependencies | 0 | 1 | 2 | 0 | 1 high not reachable (dev only) |
| Suspicious packages | 1 | 0 | 0 | — | 1 malicious · 0 suspicious · 3 trusted |
| Pinning and integrity | 0 | 1 | 4 | 2 | 6 actions pinned by tag (grouped) |
| Dependency health | — | — | 1 | 2 | |

## Vulnerable dependencies
### VD1 — <package>@<installed> · <advisory id(s)> · <severity> · <confidence>
- **Where:** `package-lock.json:LINE` (installed) · brought in by `<direct dep>` (`package.json:LINE`) · runtime | dev
- **Advisory:** <title> · affected `<range>` · fixed in `<version>` · CVSS <score> · <KEV / EPSS if checked>
- **Reachability:** reachable | not reachable | unknown — <evidence: tool output, or the call `src/x.js:42` / the search you ran>
- **Upgrade:** <smallest safe change, major bump or not; override for transitive> 
- **Verify:** <audit command that must come back clean + tests to run>

## Suspicious packages
| Id | Package | Where | Signal | Status | Evidence / what to check | Action |
|---|---|---|---|---|---|---|
| SP1 | `lodahs@4.17.21` | `package.json:11` | typosquat of `lodash` | malicious | registry: published 3 days ago, postinstall reads `~/.npmrc` | remove, add `lodash`, rotate npm and CI tokens |
| SP2 | `@acme/billing-core` | `package.json:16` | internal scope, `.npmrc` scope registry over HTTP | suspicious | does `@acme` exist on npmjs.com? | reserve scope, HTTPS registry |

## Pinning and integrity
| Id | Where | Finding | Severity | Fix |
|---|---|---|---|---|
| PI1 | `worker/requirements.txt:1` | `--extra-index-url` (dependency confusion) | high | `--index-url` to a proxy serving internal + PyPI |
| PI2 | `.github/workflows/ci.yml:9` (+5 more) | actions pinned by tag/branch | medium | pin to commit SHA |

## Dependency health
| Id | Package | Evidence | Severity | Suggestion |
|---|---|---|---|---|

## Accepted exceptions
<Advisories or findings the project explicitly accepted (ignore files such as `.nsprc`, `audit-ci.json`, `.cargo/audit.toml`, `deny.toml`, `.trivyignore`, `pip-audit --ignore-vuln` in CI) with their reason and expiry. Flag exceptions with no reason or past their expiry.>

## Not checked / limits
<No network, tools missing, private registries not reachable, lock files absent, ecosystems not covered.>

## Next steps
<At most 5, highest value first.>
```

Conventions:
- One item per package and flaw; the same advisory in several lock files is one item with all locations.
- Quote tool output verbatim when it is the evidence; never paraphrase an advisory into a different severity without saying why.
- When writing for a PR comment (for example on a Dependabot PR), keep the Summary, the gate and the items the PR adds.
