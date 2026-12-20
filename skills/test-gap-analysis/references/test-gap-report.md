# Test gap report

This extends `report-format.md` (same conventions: paths relative to the repository root with line numbers, minimal unified diffs, ordered by severity). Gaps are numbered `TG1…` in descending risk so they can be referenced ("write TG1 and TG3").

## Template

~~~markdown
## Summary
<2–4 sentences: scope, coverage now, the riskiest untested behaviour, the single most important test to add.>

**Scope:** <files / dirs / PR / commit range>   **Mode:** diff | module | full   **Language(s):** <…>
**Coverage command:** `<command actually run>` → <passed / failed / not run, and why>
**Coverage:** lines <x>% · branches <y>% (diff coverage <z>% on <n> changed lines)   **Target:** <project threshold or "none defined">
**Measured or estimated:** measured | estimated (static map; reason)

## Gaps

### TG1 — <behaviour left untested> · <severity> · risk <impact>/<exposure>/<complexity>/<change>
- **Where:** `path/to/file.ext:LINE[-LINE]` (function/class)
- **Gap:** never executed | partial branch | error path | executed but unchecked | boundary | integration seam | contract | concurrency/time | regression
- **Evidence:** <uncovered lines or branches from the report, the test that runs it without asserting, or the surviving mutant>
- **Why it matters:** <what goes wrong, for whom, if this code is wrong>
- **Proposed test:** <name and the behaviour it pins; inputs and expected outcome, with the source of the expected value>
```<language>
<full test code, in the project's framework and style, ready to paste>
```
- **Goes in:** `path/to/test_file.ext`
- **Verify:** <command> → covers lines <…>; fails when <line/condition> is broken

### TG2 — …

## Suspected defects
<Behaviours that look wrong, found while designing tests. Input, actual, expected, source of the expectation. Not tested on purpose; hand to code-analysis / fix-implementation.>

## Verification
| Test | Passes (runs) | Lines/branches newly covered | Fails when broken |
|---|---|---|---|
| `test_…` | yes (3/3) | `cart.py:23,25-28` | yes: inverted `pct <= 50` |

**Coverage before → after:** lines <a>% → <b>% · branches <c>% → <d>% (`coverage_gaps.py --compare`)

## Excluded
<Generated, vendored, trivial or intentionally excluded code, and dead code proposed for deletion, with a one-line reason each.>

## Not checked / limits
<Suites not run, services not available, languages without a coverage tool, mutation testing skipped, assumptions.>

## Next steps
<Ordered, highest value first. At most 5. E.g. add a diff-coverage gate in CI, merge integration coverage, test the remaining TG4–TG9.>
~~~

When only proposing (no write access, or the user asked for a proposal), fill *Verification* with the commands to run and leave the results empty rather than guessing them.

For a PR comment, keep the Summary, the gaps (without full test code beyond TG1–TG3) and Suspected defects.
