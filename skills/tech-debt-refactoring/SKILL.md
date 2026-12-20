---
name: tech-debt-refactoring
description: Inventory the technical debt of a codebase in any programming language (code, design, architecture, test, dependency, build and CI, documentation, operational debt), estimate its principal and its interest from evidence such as git churn, complexity, defects and lead time, and turn it into a prioritized debt-reduction plan with safe, incremental refactoring steps, a safety net and measurable exit criteria. Use when asked about technical debt, what to refactor first, a refactoring plan or roadmap, legacy code modernization, code health, or how to pay down debt; also to carry out a planned refactoring step by step without changing behaviour.
---

# Tech debt and refactoring plan

Find the debt that is **actually costing** the team, rank it by return on effort, and give a plan that can be executed in small, behaviour-preserving steps. Debt is not "code I would write differently": every item needs its **interest** (the recurring cost it causes now) and its **principal** (the effort to remove it).

Related skills: **smell-and-security-check** finds and validates smells (reuse its items as debt candidates), **best-practices-audit** scores standards, **code-analysis** reports defects, **fix-implementation** fixes bugs. Bugs and vulnerabilities found here are handed off, not mixed into the debt plan.

## Workflow

### 1. Fix the goal, the scope and the constraints
- Ask for or infer the **goal** the plan serves: faster delivery in an area, fewer incidents, an upgrade (framework, runtime, language version), onboarding, a migration. The goal decides what counts as interest. Without one, default to "reduce the cost of change in the most-changed code".
- Scope: repository, module or area. Constraints: team capacity (e.g. 20% of a sprint), deadlines, freeze periods, what must not change (public API, schema, wire format).
- Write goal, scope and constraints at the top of the report before you start.

### 2. Detect the stack and the project's context
- Run `python3 scripts/detect_stack.py <repo-root>`; read only the guides in `references/languages/` for languages in scope (sections *Best practices checklist*, *Idiomatic fixes*, *Testing*). Unknown language: `references/languages/generic.md`.
- Read what the project already knows about its debt: ADRs, `TODO`/`FIXME` conventions, debt labels in the issue tracker if available, existing static-analysis results (Sonar debt ratio, CodeClimate), postmortems, `CHANGELOG`, deprecation notices from dependencies.

### 3. Collect evidence of interest
- Run `python3 scripts/debt_hotspots.py <repo-root>` (stdlib only, read-only). It ranks files by **churn × complexity** from `git log` and lists cold debt (complex but untouched) and debt markers (TODO/FIXME, lint suppressions, deprecations). Use `--since` to match the goal's horizon and `--json` for raw data. Check summary.history_status before ranking. With partial history, churn is a lower bound. With unavailable history, ignore churn and scores. Only infer cold debt from complete history.
- Add what the project's tools measure (complexity, duplication, coverage, outdated or vulnerable dependencies, build time, flaky tests); commands and signals per category are in `references/debt-catalog.md`.
- Use history for co-change and defects: files that change together across module boundaries, files touched by `fix`/`bug`/`revert` commits (`git log --format=%s -- <file>`), many authors on one file.
- Evidence first, opinion last: a complex file nobody touches has low interest; a simple-looking module that every incident passes through has high interest.

### 4. Build the debt inventory
Use the categories in `references/debt-catalog.md`. For each item record: id (`TD1…`), category, location (`path:line` or module), the evidence, the **interest** (what it costs now, with numbers where possible), the **principal** (effort S/M/L/XL with a one-line reason) and the **risk of the change** (blast radius, test coverage of the area). Classify intent if it helps the conversation (deliberate vs inadvertent, prudent vs reckless). Group repeated instances into one item with a count. Respect documented, accepted debt: list it as accepted, not as a finding.

### 5. Prioritize
Score each item with `references/prioritization.md` (interest, alignment with the goal, risk reduction, effort, change risk) and place it in a quadrant: **do now** (high interest, low effort), **plan** (high interest, high effort), **opportunistic** (low interest, low effort: fix when touching the code, boy-scout rule), **accept / monitor** (low interest, high effort). Say why the top 3 are on top in one sentence each. Items that block others (no tests in the area, missing seams) go first in their chain.

### 6. Design each refactoring
For every item in **do now** and **plan**, use `references/refactoring-playbook.md`:
- **Safety net first**: which tests already cover the behaviour; if none, characterization (golden master) tests to write before touching code.
- **Technique**: name the refactoring (extract function, introduce parameter object, replace conditional with polymorphism...) or the large-scale strategy (strangler fig, branch by abstraction, parallel change / expand-contract, Mikado method) and why it fits.
- **Steps**: small, ordered, each one leaves the build green and is shippable on its own; behaviour changes and refactorings never share a commit.
- **Exit criteria**: a measurable target (complexity below N, cycle removed, dependency on X gone, coverage of the module above N%, build under N minutes) and the guard that prevents regression (lint rule, architecture test, CI check).

### 7. Write the plan
Use `references/debt-plan-report.md`. Phases: **Quick wins** (≤ 1 day each), **Next** (fits in the stated capacity over 1–2 sprints), **Structural** (multi-sprint, with milestones). Every item has an owner role, effort, expected payoff and the metric to track. End with what was not checked and at most 5 next steps.

### 8. Execute, only when asked
Do not edit files while planning. When the user asks to carry out a step: confirm the safety net runs green, apply one refactoring at a time, run the tests after each step, keep each change behaviour-preserving and reviewable, and stop and report if a test changes outcome. Prefer the IDE or language tooling for mechanical refactorings (rename, move, extract) listed in the playbook. Defects discovered on the way go to **fix-implementation** as separate changes.

## Rules
- No debt item without evidence and its interest. Taste, formatting and naming preferences are not debt.
- Never invent metrics, churn, durations or tool output. Mark estimates as estimates and say what they rest on.
- Prefer incremental change over rewrites. Recommend a rewrite only with the reason incremental change cannot work, and a strangler-fig path to get there.
- Do not mix bug fixes, features and refactoring in one step; refactorings keep behaviour identical.
- A refactoring without a safety net is a risk item, not a quick win: put the tests in the plan first.
- Large inventories: report the top 15 items by priority and give counts per category for the rest.
