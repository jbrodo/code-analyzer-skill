---
name: test-gap-analysis
description: Assess coverage reports, weak assertions and missing tests for a module or change. Use to identify gaps, propose test cases or add tests when requested.
---

# Test gap analysis

Find the code that no test exercises, or that tests run without checking, decide which gaps matter, and close them with tests that prove behaviour. Coverage is the measuring tool, not the goal: a covered line with no assertion on its result is still untested, and a gap in trivial glue code is not worth a test.

Related skills: a behaviour that looks wrong while you write its test goes to **code-analysis** (report) or **fix-implementation** (fix); a missing test strategy for the whole project is a finding for **best-practices-audit**.

## Workflow

### 1. Fix the scope and the mode
For analysis or proposals, keep the checkout unchanged, use supplied reports or a disposable copy, skip step 8 and mark verification pending. Only add tests when requested.
- **Diff / PR mode**: the changed lines and the code they touch. Question: is every new or changed behaviour tested? This is the default for a PR or a branch.
- **Module / full mode**: a file, package or repository. For a large repository, start from the riskiest modules (step 5) and say what you covered.
- Note the project's own target if it has one (coverage threshold in CI, `fail_under`, `coverageThreshold`, JaCoCo rules, Sonar gate) and use it instead of generic numbers.

### 2. Learn the stack and the test conventions
- Run `python3 scripts/detect_stack.py <repo-root>`; read the guides in `references/languages/` for languages in scope (section *Testing*). Unknown language: `references/languages/generic.md`.
- Read a few existing tests next to the code in scope: framework, file naming and location, fixtures and factories, how they fake time, network, database and randomness, assertion style. New tests must look like them.
- Find how the project measures coverage: CI config, `Makefile`, `package.json` scripts, `pyproject.toml`/`.coveragerc`, `jacoco`/`kover` plugins, `coverlet`, `codecov.yml`. Use that command first.

### 3. Measure
- Run the tests with coverage, with branch coverage on where the tool supports it. Commands and report formats per language are in `references/coverage-tools.md`. Do not install heavy toolchains, change CI, or run tests that touch real external services without asking.
- Read the report with `python3 scripts/coverage_gaps.py <report> [--source <src-dir>]` (stdlib only, read-only). It auto-detects LCOV, Cobertura, JaCoCo, Clover, Go coverprofile, coverage.py JSON, Istanbul and SimpleCov, and prints uncovered line ranges and partial branches per file, most missing first. `--source` also lists files absent from the report, which many tools leave out of the report. For a PR use a clean checkout of the head and pass `--diff <sha>` with the result of `git merge-base <base> HEAD`. For a direct working tree comparison pass `--diff <base-ref>` to measure **diff coverage** of the changed lines only. With `--fail-under`, exit 1 means measured coverage below the threshold and exit 2 means incomplete data or an error. Check unreported_files, and treat null line_pct as unmeasured even when a documentation-only diff exits successfully. Save `--json` output as the baseline for step 8.
- If coverage cannot be run (no toolchain, broken build, missing services), say why and fall back to a **static map**: for each public function, class, endpoint or command in scope, search the test tree for references (`rg -n '\bname\b' <test-dirs>`). Mark the result *estimated* in the report, since a reference is not execution.

### 4. Look past line coverage
For the code in scope, check what coverage does not show (details and signals in `references/test-design.md`):
- **Covered but unchecked**: tests that call the code but assert nothing about the result, only that it does not throw, or only through a broad snapshot.
- **Missing paths**: partial branches, error and exception handlers, early returns, `default`/`else` cases, retries and timeouts, cleanup on failure.
- **Missing values**: boundaries (0, 1, empty, max, negative, off-by-one), invalid input, null/None, Unicode, large input, time zones and DST, money rounding, concurrency.
- **Missing levels**: units tested only through mocks with no test of the real integration (SQL, HTTP client, serialization, configuration).
- Where the project has a mutation testing tool, or the module is critical, run it on the module in scope (`references/coverage-tools.md`): surviving mutants are tests that execute code without checking it.

### 5. Rank the gaps by risk
Score each gap with `references/test-design.md` (*Risk ranking*): what breaks if this code is wrong (money, security, data loss, crash, cosmetic), how exposed it is (public API, user input, background job), how complex it is, and how often it changes (`git log --format= --name-only -- <path> | sort | uniq -c | sort -rn | head`). Map the result to the levels in `references/severity-rubric.md`. Leave out generated code, vendored code, trivial accessors, and code the project excludes from coverage on purpose; list them as excluded, not as gaps.

### 6. Design the missing tests
For each gap worth closing, design the test from the **contract** (docs, types, names, callers, the issue or the PR description), not from what the code happens to do today:
- One behaviour per test, named after it (`rejects_coupon_above_50_percent`), with arrange / act / assert and a precise assertion on the outcome.
- For each public error path, assert the specific exception class and its stable contract (error code, offending input in the message or structured field, and unchanged state). Use a distinctive message fragment rather than matching incidental wording. In pytest, capture the exception and assert the relevant field or substring even in a proposal. Never echo sensitive input.
- For each parser or numeric conversion, compare empty, malformed, signed, boundary and unknown variants. Trace failures before validation as well as explicit rejection. Flag unexpected conversion exceptions or accepted invalid values as suspected defects, separately from tests of agreed behaviour.
- Choose the cheapest level that proves the behaviour: unit first, integration where the risk is in the wiring, end-to-end only for a critical user path.
- Pick inputs with the techniques in `references/test-design.md` (equivalence classes, boundaries, decision tables, state transitions, property-based tests for parsers, serializers and pure functions).
- Keep tests deterministic: fake time, seed randomness, no real network, no sleeps, no order dependence.
- If the current behaviour looks wrong, do **not** write a test that locks it in. Record it as a suspected defect with the input and the output you expect, and hand it to **code-analysis** or **fix-implementation**.

### 7. Propose or write
- By default, deliver the proposal: the ranked gaps with the full test code for the top ones, ready to paste into the file where it belongs.
- When the user asks you to add the tests, write them in the project's test tree and style. Change only test code and test fixtures; if a unit cannot be tested without changing production code (hidden dependency, global state, time), propose the smallest seam (inject a clock, pass a dependency) as a separate change and say why.

### 8. Verify
- The new tests pass, and pass again on a second run (and on a third run for anything with time, concurrency or I/O).
- Re-run coverage and compare with the baseline: `python3 scripts/coverage_gaps.py <new-report> --compare baseline.json`. Every target line or branch you claimed must now be covered; say which ones still are not.
- Check that each new test fails when behaviour breaks. Mutate only an isolated copy containing the current changes and proposed tests. Run the targeted test before and after the mutation and verify the failure reason. If isolation is unavailable, report mutation testing as pending. Never restore or overwrite the user's files to undo a mutation.
- Run the project's linter and type checker on the new test files. Report the exact commands and results; if something could not be run, say so.

### 9. Report
Before delivering even a proposal, review each exception assertion against a hypothetical change that keeps the exception type but drops its required payload. If the test would still pass, add an assertion on the stable field or message fragment. Check each conversion for a malformed input that bypasses the intended error. Keep those defects separate from expected behaviour.

Use `references/test-gap-report.md` (it extends `references/report-format.md`): coverage before and after (overall and, in diff mode, diff coverage), the ranked gaps `TG1…` with location, risk, the behaviour left untested and the proposed test, suspected defects found on the way, what was excluded and why, and at most 5 next steps.

## Rules
- Never invent coverage numbers, line numbers or test results. Quote what you ran and what it printed; mark static estimates as estimates.
- No coverage gaming: no test without a meaningful assertion, no assertions on mocks only, no calling code just to mark lines as covered.
- Never weaken or delete existing tests, add skips, lower a threshold, or widen coverage exclusions to make the numbers look better.
- Never assert a behaviour you believe is a bug; report it instead.
- Tests must not touch production systems, real credentials, or the network outside the project's test doubles.
- When the right behaviour is a product decision you cannot infer, write the question with the options instead of guessing, and keep the test pending only if the project already uses that convention.
