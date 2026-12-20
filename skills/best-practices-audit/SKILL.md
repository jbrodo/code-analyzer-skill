---
name: best-practices-audit
description: Audit a codebase, module or change in any programming language against coding best practices and the project's own standards (design principles, error handling, security, testing, readability, tooling, documentation, observability), and produce a scored checklist with evidence and a prioritized improvement plan. Use when asked whether code follows best practices, clean code, conventions or standards, or for a code quality or maturity assessment.
---

# Best-practices audit

Check whether code follows good engineering practice **for its language and its project**, with evidence for every verdict, and turn the gaps into a prioritized plan. This is a conformance check, not a bug hunt: defects found on the way are listed and handed to **code-analysis** / **fix-implementation**.

## Workflow

### 1. Establish the baseline (in this order of precedence)
1. **Project rules**: `CONTRIBUTING*`, `CLAUDE.md`/`AGENTS.md`, style guides in `docs/`, linter/formatter configs, PR templates, ADRs. These override everything below.
2. **Language guide**: run `python3 scripts/detect_stack.py <repo-root>`, then read the matching files in `references/languages/` — section *Best practices checklist* (and *Security pitfalls*). Unknown language → `references/languages/generic.md`.
3. **Universal principles**: `references/principles.md`.
State the baseline used in the report. Do not penalise a project for a deliberate, documented deviation.

### 2. Collect measurable evidence first
Prefer numbers and tool output over impressions (commands in `references/audit-checklist.md` § *Measuring*):
- Lint/type/format status with the project's configuration (count of warnings by rule).
- Complexity and size hot spots (e.g. `lizard` works for most languages; or the language's own linter rules).
- Test presence, test run result, coverage if available.
- Duplication (e.g. `jscpd`), dependency health (audit tools, outdated/unpinned deps).
- Repository hygiene: CI, README, lock files, secrets scanning, `.gitignore`.

### 3. Assess each category
Go through the categories in `references/audit-checklist.md`. For each check record **Pass / Partial / Fail / N/A**, the evidence (`path:line`, metric, tool output) and, for Partial/Fail, a concrete remediation. Sample representative files for large codebases (entry points, core domain, most-changed files) and say which you sampled.

### 4. Score
Per category: Pass = 2, Partial = 1, Fail = 0, N/A excluded; category score = points / max × 100. Overall = weighted average (default weights in the checklist; security and correctness-related categories weigh more). Map to a maturity level: **≥ 85 Strong · 70–84 Good · 50–69 Needs work · < 50 At risk**. Scores are a summary; the evidence matters more.

### 5. Prioritize
Rank remediations by impact ÷ effort. Quick wins (configuration, enabling a linter rule, adding CI step) come first; large refactors get a phased plan. Each item: what, where, why it matters, effort (S/M/L), and the check it fixes.

## Report

~~~markdown
## Audit summary
<3–5 sentences: overall maturity, strongest and weakest areas, top 3 actions>

**Scope:** …   **Baseline:** project rules + <language guides> + principles   **Evidence:** <tools run, files sampled>

## Scorecard
| Category | Score | Pass | Partial | Fail | Key evidence |
|---|---|---|---|---|---|
| Security | 62 | 5 | 2 | 2 | `api/users.py:41` string-built SQL |
| … | | | | | |
| **Overall** | **71 – Good** | | | | |

## Gaps
### <Category>
- **[Fail] <check>** — `path:line` — <evidence> → <remediation> (effort S/M/L)

## Defects found (hand off to code-analysis / fix-implementation)
- …

## Improvement plan
1. Quick wins (≤ 1 day): …
2. Next (≤ 1 sprint): …
3. Structural: …
~~~

## Rules
- Every Fail/Partial cites evidence; no verdicts from file names alone.
- Judge against the language's idioms and the project's conventions, not personal taste.
- Do not mass-reformat or refactor during an audit; propose changes.
- Be explicit about sampling and about checks you could not perform.
