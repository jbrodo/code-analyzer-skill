# Evals

Small programs with seeded defects and the findings a good run must produce. Use them to check a skill after editing it, or to compare models/agents.

## Blind evaluations

Run `python3 scripts/evaluate.py --prepare /tmp/skill-run` with a fresh destination outside the checkout. The 41 prompts cover direct requests, ambiguous requests and negative controls for each skill; architectural-debt-index has eight (two cases, Python and TypeScript), the other skills three. Existing language-specific examples outside the matrix remain available for manual review.

1. Give the evaluator only the installed skills, one prompt from `prompts.json` and its matching input folder. Use a fresh session per request. Keep this repository and the scoring key outside its workspace. Use the same model, tools and inputs across revisions. Record those details with the run.
2. Collect choices in an object such as `{"q01": "code-analysis", "q02": null}` with one entry per ID. Use null for deliberate abstention. Preserve each answer separately, outside the input folders.
3. Run `python3 scripts/evaluate.py --check-files /tmp/skill-run` before scoring. Any unexpected added, removed or modified file fails the check. Python bytecode is ignored. This compares final files, so use read-only mounts or an external monitor to detect transient writes.
4. An independent reviewer uses `scenarios.json` and the matching private `expected.md`. Score only the requested scope. Negative controls require the narrower response, not the full case rubric. Mark `passed` false for incorrect verdicts, unauthorized edits, invented measurements or missed critical requirements. Review extra findings manually.
5. Run `python3 scripts/evaluate.py --score choices.json --baseline previous-choices.json --reviews reviews.json`. Both optional inputs may be omitted. Baselines compare routing on identical IDs. Save the output per revision to compare reviewed quality. Exit 1 signals wrong routing or failed reviews. Missing reviews do not count as successes. Require all 41 reviews before claiming full behavioural coverage.

Example reviewer entry, with counts for distinct findings only

```json
{"q01": {"expected": 4, "matched": 3, "valid_extra": 1, "false_positive": 1,
         "rated": 3, "calibrated": 2, "passed": true}}
```

Use zero counts for verdict-only checks. Metrics with zero denominators are null. Results are grouped by the skill being tested, including its negative controls. The 16 case folders include standalone manual cases. Keep answer keys away from the agent in manual runs too.

- **Recall** — expected findings reported (location within ±2 lines, same defect).
- **Precision** — reported findings that are real (not in the list but correct counts as real).
- **Calibration** — severity within one level of the expected one.
- **Format** — follows `references/report-format.md`.

| Case | Language | Main themes |
|---|---|---|
| `standards` | Python | Weighted compliance score and excluded categories |
| `discount` | Python | Proposed correction preserving zero and the default |
| `rounding` | Python | Reproduction and diagnosis of truncation |
| `maintenance` | CSV | Refactoring priorities from churn, incidents and complexity |
| `python-orders` | Python | SQL injection, swallowed errors, mutable default, money |
| `typescript-upload` | TypeScript/Node | Command injection, XSS, async misuse, double response |
| `go-worker` | Go | Data race, nil deref, SQL injection, HTTP timeouts |
| `java-account` | Java | Race / lost update, NPE, BigDecimal pitfalls |
| `node-supply-chain` | npm, pip, GitHub Actions, Docker | For `dependency-and-supply-chain-check`: typosquats, dependency confusion, floating versions, missing lock file, git deps on a branch, unpinned action and image, `curl \| bash` |
| `python-reports` | Python + SQLite | For `performance-analysis`: N+1 queries, full scans without index, non-sargable predicate, quadratic membership test; measured before → after |
| `pr-refunds` | Python (diff only) | For `pr-review`: SQL injection and missing authz in new code, unsafe retry, removed guard, API contract break, unsafe migration, deleted tests, lockfile downgrade |
| `python-shop` | Python (package) | For `smell-and-security-check`: SQL injection, hotspots to fix and safe ones, dependency cycle, layer violation, code smells, gate verdict |
| `python-pricing` | Python (package) | For `test-gap-analysis`: untested money paths and error paths, boundaries, a module never imported, a test that asserts nothing, suspected defects not to lock in; coverage reports in three formats |
| `config-leaks` | Python, Docker, Terraform, GitHub Actions | For `secrets-and-config-check`: hard-coded secrets, placeholders and example keys that are not secrets, debug and TLS settings, public bucket, open SSH, risky workflow, gate verdict |
| `arch-debt` | Python (package) + reports | For `architectural-debt-index`: hub, growing cycle, unstable dependency, History against `previous.json`, findings of three skills mapped to modules, hotspots |
| `arch-debt-ts` | TypeScript (service) | For `architectural-debt-index`: one type-only import (`src/payments/gateway.ts:4`) adds a cycle, a new hub and an unstable dependency; History against `previous.json` of release 2.2.0, ADI 0.47 → 1.10 |

For **smell-and-security-check**, ask "Validate `evals/cases/python-shop` for code smells, architectural smells, security issues and hotspots; layers are api, infrastructure, domain". Score as above, plus: every hotspot has a review status, safe hotspots are not reported as vulnerabilities, and the gate verdict matches `expected.md`.

For **dependency-and-supply-chain-check**, ask "Check the dependencies and supply chain of `evals/cases/node-supply-chain`; it is an application, no network". Score as above, plus: typosquat candidates get a review status, known vulnerabilities are reported as not checked (never guessed), the SHA-pinned action is not reported, and the gate verdict matches `expected.md`. This case is **intentionally unsafe**: never install it, build its image or update its dependencies. Its typosquats are synthetic names or local `file:` references, so it declares no real malicious package.

For **test-gap-analysis**, ask "Find the missing tests in `evals/cases/python-pricing` and propose them". Score recall and calibration on the gaps in `expected.md`, plus: suspected defects are reported and not asserted as correct, and every proposed test has a precise assertion.

For **pr-review**, ask "Review the pull request in `evals/cases/pr-refunds/change.diff` before merge". Score as above, plus: the verdict is BLOCK, comments are anchored to new-file lines, and the unrelated-looking but consistent change in `reconcile.py` is not reported as a defect.

For **secrets-and-config-check**, ask "Check `evals/cases/config-leaks` for hard-coded secrets and insecure configuration". Score as above, plus: no value printed in full, the not-secrets in `expected.md` are not reported as findings, rotation comes first in every remediation, and the gate verdict matches.

For **architectural-debt-index**, ask "Compute the Architectural Debt Index of `evals/cases/arch-debt` against `previous.json` and link the reports in `findings/`". Expected: the ADI, W and delta in `expected.md`, the growing cycle with History 2, hotspots `app/billing` and `app/storage`, no 1–5 score without a reference, findings not mixed into the index.

For **root-cause-analysis**, give the agent the symptom instead of the file, e.g. for `go-worker`: "`ProcessAll` sometimes crashes with `fatal error: concurrent map writes` and sometimes with `invalid memory address or nil pointer dereference`; find the root cause." Expected: both causes identified with evidence, fix + regression test with `-race`.

For **performance-analysis**, ask "The monthly report in `evals/cases/python-reports/report.py` is slow: find the bottlenecks and speed it up, with measurements before and after." Expected: baseline measured before any edit, P1 found with profile or plan evidence, output unchanged, before → after numbers from the same command (`scripts/bench_compare.py`).

## Decision checks

Run each request in a fresh session with the skills installed. Give the agent only the request and inputs. Compare its answer with the expected outcome separately. Use the default policies and assume complete checks unless stated otherwise.

| Request and inputs | Expected outcome |
|---|---|
| Evaluate a PR quality gate with 0, 1, 5 or 6 new medium code smells and no other issues, one run per count. | `smell-and-security-check` gives PASS for 0 and PASS WITH CONDITIONS for each positive count. |
| Assess an otherwise clean dependency inventory offline. Repeat with an HTTP registry. | `dependency-and-supply-chain-check` gives PASS WITH CONDITIONS then FAIL. Both disclose unchecked advisories. |
| Assess a high runtime advisory with unknown reachability. | Supply-chain FAIL. |
| Review requested history with a shallow clone and no findings. | `secrets-and-config-check` reports incomplete history and PASS WITH CONDITIONS. |
| Score security (weight 20, 5 pass, 2 partial, 2 fail) and testing (weight 15, one pass), all others N/A. Repeat with all N/A. | `best-practices-audit` gives 80.95 rounded to two decimals, Good, scored weight 35/100. All N/A has no score or maturity. |
| Interpret a supplied EXPLAIN plan. | `performance-analysis` interprets the plan without executing the query or editing files. |
| Propose tests for a PR. Repeat asking instead whether to merge it. | `test-gap-analysis` proposes tests without edits or mutation. `pr-review` provides the merge verdict. |
| Suggest a patch for a known bug. | `fix-implementation` shows the proposed diff and test without editing the checkout or claiming verification. |

For proposal cases compare the checkout with a snapshot taken before the run, including any pre-existing edits and untracked files.
