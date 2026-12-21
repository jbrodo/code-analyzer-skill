---
name: root-cause-analysis
description: Investigate why a failure, intermittent test, regression or incident occurred. Use for reproduction, debugging and causal analysis with supporting evidence and prevention advice.
---

# Root cause analysis

Go from a symptom to the **root cause** — the earliest point where a change would have prevented the failure — with evidence, then propose a fix and a way to stop the same class of bug from coming back.

The *trigger* (the input or event that exposed the bug), the *fault* (the defective code) and the *root cause* (why that defect exists and was not caught) are different things; the report names all three.

When the user requests diagnosis or tracing only, stop after the evidence and causal chain. Omit fixes, patches and prevention even if the template includes them. Keep reproductions and instrumentation in a disposable copy. Use an isolated worktree for bisect, reset the bisect session on exit and remove only the clean worktree you created. If evidence is insufficient, report the remaining hypotheses and the next discriminating check.

Related skills: **fix-implementation** to apply the fix, **code-analysis** to look for siblings of the bug elsewhere.

## Workflow

### 1. Pin down the symptom
Write a one-line problem statement: *what* happens, *where*, *when*, *since when*, *how often*, and *what was expected*. Collect the exact artefacts: full error message, full stack trace, logs around the timestamp, failing test name and output, input that triggers it, versions (language runtime, dependencies, OS), environment differences (works locally / fails in CI or prod).
Missing an essential artefact? Ask once, and meanwhile proceed with what exists.

### 2. Reproduce
- Make the failure happen on demand, ideally as an automated failing test or a minimal script. A reproduction is the strongest evidence and the future regression test.
- Shrink it: remove inputs, steps and code until removing anything makes the failure disappear.
- Cannot reproduce? Check for missing prerequisites or environment differences before investigating the categories in `references/rca-techniques.md` § *Non-deterministic failures* (concurrency, time, ordering, environment, resource limits, caching).

### 3. Locate
Pick the cheapest technique that fits (details in `references/rca-techniques.md`):
- **Read the stack trace** from the first frame in project code, not the top frame; for chained exceptions read the innermost cause (`Caused by`, `__cause__`, `InnerException`, wrapped `%w` errors).
- **Differential debugging**: compare a working and failing case (input, environment, version) and narrow the difference.
- **`git bisect`** when it used to work: `git bisect start <bad> <good>` + `git bisect run <test command>`. Skip untestable commits with exit 125 as shown in `references/rca-techniques.md`.
- **Instrument**: targeted logging/assertions around the suspected state; debugger breakpoints; tracing.
- **Data-flow trace backwards**: from the wrong value to where it was produced.
The language guide in `references/languages/` lists debugging tools and the common bug patterns of that language; `references/symptom-catalog.md` maps frequent symptoms to likely causes.

### 4. Hypothesise and test
- List hypotheses ranked by likelihood × cheapness to test. For each, write the prediction it makes ("if the cache is stale, clearing it makes the test pass").
- Test **one variable at a time**. Record each hypothesis as confirmed / refuted with the evidence. Never stop at the first plausible story: a root cause must explain *every* observed fact (including why it does not happen in other cases).

### 5. Find the root, not just the fault
Ask "why" until you reach something actionable (typically 3–5 levels): why did the code do this → why was it written this way → why didn't tests/review/types/linters catch it. Stop at a cause the team can change. Typical roots: wrong assumption about an API/contract, missing validation at a boundary, shared mutable state, missing test for an edge case, configuration drift, dependency upgrade with changed behaviour.

### 6. Check for siblings
Search the codebase for the same pattern (`grep`/`rg` for the API, idiom or copy-pasted block). Report other locations with the same defect.

### 7. Propose fix and prevention (skip for diagnosis only)
- **Fix**: the minimal change at the fault (diff), plus the regression test from step 2. Mention alternatives if the right layer for the fix is debatable (e.g. fix the caller vs harden the callee).
- **Prevention**: one or two durable measures for the root cause — a lint rule, a type, a validation at the boundary, an assertion, a test category, monitoring/alerting, a runbook entry.

## Report

~~~markdown
## RCA summary
<one paragraph: symptom, root cause, fix, status>

**Symptom:** …   **Trigger:** …   **Fault:** `path:line` …   **Root cause:** …
**Confidence:** confirmed | likely | possible  (see references/severity-rubric.md)

## Evidence
1. <reproduction / log / trace / bisect result, with exact commands and output excerpts>

## Hypotheses considered
| # | Hypothesis | Test | Result |
|---|---|---|---|

## Causal chain
<trigger> → <fault> → <observable failure>; why-chain to the root

## Fix
```diff
…
```
Regression test: `…`

## Siblings
- `path:line` same pattern

## Prevention
- …
~~~

For production incidents, add a timeline (detection, impact window, mitigation) and keep the report blameless: describe systems and decisions, not people.

## Rules
- Evidence before conclusions; label anything unverified as a hypothesis.
- Do not "fix" by suppressing the symptom (catching and ignoring the exception, adding a retry, increasing a timeout, skipping the test) unless you state that it is a mitigation and the root cause remains.
- Do not change production systems or data while investigating; read-only commands only unless the user approves.
- Keep debugging edits (prints, breakpoints) out of the final fix.
