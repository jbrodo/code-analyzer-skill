# Test design: what is a gap, which gaps matter, which tests close them

## Kinds of gap

| Gap | How to see it | Typical test that closes it |
|---|---|---|
| **Never executed** | Uncovered lines; files missing from the report (`--source`) | Unit test of the unit's main behaviour, then its error paths |
| **Partial branch** | `partial branches` in `coverage_gaps.py`, `BRDA` with 0 hits, JaCoCo `mb > 0` | One test per untaken outcome of the condition |
| **Error path** | Uncovered `except` / `catch` / `if err != nil` / `rescue` / `Result::Err` arms, cleanup in `finally` / `defer` | Inject the failure (fake that raises, invalid input, closed connection) and assert the error type, message, state rollback and cleanup |
| **Executed but unchecked** | Covered code whose tests have no assertion on its result; only `assert not raises`; only `toMatchSnapshot` on a large object; assertions on mocks only; surviving mutants | Add precise assertions on output and side effects; replace broad snapshots with targeted checks |
| **Boundary** | Comparisons (`<`, `<=`, `len`, ranges, pagination), limits, rounding | Values at, just below and just above each boundary |
| **Integration seam** | Every test mocks the database, HTTP client, queue, file system or framework | One integration test against the real dependency (container, in-memory engine, recorded HTTP) for the query, the mapping, the serialization |
| **Contract** | Public API, CLI, file format, message schema with no test pinning it | Contract or golden test on the public shape (status codes, fields, exit codes) |
| **Concurrency / time** | Locks, async, retries, timeouts, schedules, `now()` | Deterministic test with a fake clock or controlled scheduler; race detector where available |
| **Regression** | A bug fixed in history (`git log --grep=fix`) with no test added | Test that reproduces the original bug |

## Signals of tests that check nothing

Search the tests in scope for these before trusting coverage:
- No `assert` / `expect` / `Assert.` / `require.` / `t.Error` in the test body, or only `assertNotNull(result)` / `toBeDefined()`.
- `try { … } catch { }` or `pytest.raises(Exception)` around the act step: any failure passes.
- Assertions only on mock calls (`verify(mock).save(any())`) while the returned value or the stored state is never checked.
- Expected values computed with the same code under test (`assert f(x) == f(x)`, or the test re-implements the formula).
- Snapshot files that were regenerated in the same commit as the behaviour change.
- `skip`, `xit`, `@Disabled`, `t.Skip`, `#[ignore]` without an issue or a reason: count them as untested.

## Risk ranking

Score each gap on four factors, 1 (low) to 3 (high), and rank by the sum. Ties go to the gap that is cheaper to close.

| Factor | 1 | 2 | 3 |
|---|---|---|---|
| **Impact if wrong** | cosmetic, logging, internal tooling | wrong result on a secondary path, recoverable error | money, security or authorization, data loss or corruption, crash on a main path, legal or PII |
| **Exposure** | dead or internal-only code | called from other modules, background jobs | public API, user input, external integrations |
| **Complexity** | straight-line code, trivial mapping | a few branches, simple state | many branches, parsing, state machines, concurrency, date/time, arithmetic with rounding |
| **Change rate** | untouched for a year | changed a few times | changed often, or changed in this PR |

Map to the severity scale of `severity-rubric.md`: sum 11–12 → `critical`, 9–10 → `high`, 7–8 → `medium`, 5–6 → `low`, 4 → `info` (usually not worth a test). Say the factor values in the report so the ranking can be challenged.

Not gaps (list as excluded): generated code, vendored code, trivial getters and setters, `__repr__`/`toString`, framework wiring with no logic, code the project excludes on purpose (`pragma: no cover`, `coverage.exclude`), and dead code (propose deleting it instead of testing it).

## Choosing inputs

- **Equivalence classes**: one representative per class of input that the code treats the same way (valid, each kind of invalid, empty).
- **Boundaries**: for each limit, the value on it and one on each side; for collections, empty, one element, many; for strings, empty, whitespace, Unicode, very long.
- **Decision tables**: when the outcome depends on several conditions, one test per meaningful combination, not every combination.
- **State transitions**: for objects with a lifecycle, each allowed transition and at least one forbidden one.
- **Property-based tests** (Hypothesis, fast-check, jqwik, FsCheck, proptest, rapid, PropCheck): for pure functions, parsers and serializers. Good properties: round-trip (`decode(encode(x)) == x`), invariants (total never negative), idempotence, equivalence with a simple reference implementation.
- **Error injection**: for each external call, a test where it fails, times out or returns malformed data.

## Writing the test

- Name the behaviour, not the method: `total_rejects_unknown_country`, `refund_is_zero_when_fee_exceeds_amount`.
- Arrange / act / assert, one behaviour per test; parameterize (`pytest.mark.parametrize`, `test.each`, `@ParameterizedTest`, table-driven tests in Go) instead of copy-paste.
- Assert the exact outcome: value, error type and message fragment, state after the call, emitted events, calls to collaborators only when the call itself is the behaviour.
- Use the project's fixtures, factories and builders; do not create a parallel set.
- Deterministic: fake clock, fixed seed, temporary directories, no real network, no `sleep`; every test runs alone and in any order.
- Fast: a unit test runs in milliseconds; mark slow integration tests the way the project does.
- Expected values come from the contract or from an independent calculation, never from running the code under test and copying its output (unless it is a characterization test, see below).

## Legacy code with no tests

1. Start with **characterization tests**: record what the code does today on representative inputs, and label them as such, so a later change is visible. Do not label them as the correct behaviour.
2. Add a seam only where needed to test (inject the clock, the database, the HTTP client) with the smallest change, proposed separately from the tests.
3. Then write behaviour tests for the risky paths found in the ranking, and replace characterization tests as the contract becomes known.

## When the current behaviour looks wrong

Stop writing that test. Record a suspected defect with the input, the actual output and the expected output with its source (docs, types, caller, issue). Keep it out of the gap list, and hand it to **code-analysis** or **fix-implementation**. A test that asserts a bug makes the bug harder to fix.
