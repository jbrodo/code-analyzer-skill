# Technical debt catalog

Technical debt is any property of the code or its environment that makes the next change slower, riskier or more expensive than it needs to be. Each item has a **principal** (effort to remove it) and an **interest** (recurring cost while it stays). Report an item only with evidence of its interest.

Severity follows `severity-rubric.md` when an item also carries a defect or security risk; otherwise use the priority score in `prioritization.md`.

## Interest signals (any category)
| Signal | How to measure | What it means |
|---|---|---|
| Churn × complexity | `python3 scripts/debt_hotspots.py <root>` | Complex code that changes often: every change pays the interest |
| Defect density | `git log --format=%s -- <path> \| grep -icE 'fix\|bug\|revert\|hotfix'`; issue tracker labels | The area breeds bugs |
| Co-change across modules | `git log --format=@@ --name-only` and count file pairs changed together | Hidden coupling, shotgun surgery |
| Lead time / review friction | PR cycle time per area, number of review rounds, if the platform exposes it | Change in this area is slow |
| Knowledge concentration | authors per file in `debt_hotspots.py` (1 author on a hotspot = bus factor 1) | Risk when that person is away |
| Incidents | postmortems, on-call notes, `revert` commits | Production cost |
| Workarounds | TODO/FIXME/HACK, lint suppressions, `# type: ignore`, copy-paste with small edits | Known debt the team already pays around |

## Categories

### Code debt
Long and complex functions, God classes, duplication that already diverged, dead code, primitive obsession, deep nesting, boolean flag arguments. Detail and thresholds: the code smell catalog in **smell-and-security-check**; tools: `lizard`, `jscpd`/PMD CPD, `radon`, `eslint` complexity rules, `gocyclo`, `clippy`, PMD, `detekt`, RuboCop Metrics, PHPMD.
- Interest: time to understand and change, bugs on rare branches, merge conflicts.

### Design and architecture debt
Dependency cycles, layer violations, hub and god components, leaky abstractions, wrong module boundaries, a shared database used as an integration API, synchronous chains between services. Tool: `dependency_graph.py` from **smell-and-security-check**, ArchUnit, import-linter, dependency-cruiser, deptrac.
- Interest: changes that ripple across modules, impossible independent deploys or tests.

### Test debt
Missing tests on hotspots, flaky tests, slow suites, tests coupled to implementation (excessive mocking), no integration tests at boundaries, coverage that hides untested branches.
- Measure: coverage per module (`coverage`, `jest --coverage`, JaCoCo, `go test -cover`, `cargo llvm-cov`), flaky rate from CI reruns, suite duration.
- Interest: fear of change, manual QA, regressions. Test debt in a hotspot blocks every other refactoring there: it comes first.

### Dependency and platform debt
Outdated or end-of-life runtimes and frameworks, unmaintained libraries, unpinned versions, vulnerable dependencies, forks of upstream libraries, deprecated APIs still in use.
- Measure: `npm outdated`, `pip list --outdated`, `mvn versions:display-dependency-updates`, `gradle dependencyUpdates`, `go list -u -m all`, `cargo outdated`, `bundle outdated`, `composer outdated`, `dotnet list package --outdated`; vulnerability audits (`npm audit`, `pip-audit`, `osv-scanner`, `cargo audit`, `govulncheck`); end-of-life dates of the runtime; deprecation warnings in build logs.
- Interest: security exposure, blocked upgrades, upgrade cost that grows with every skipped major version. Hand vulnerable dependencies to **smell-and-security-check** / **fix-implementation**.

### Build, CI and tooling debt
Slow or non-reproducible builds, manual release steps, missing lint or type checks, warnings ignored by default, no lock file, environment drift between dev and production.
- Measure: build and CI duration, failure rate unrelated to code changes, count of manual steps in the release doc, warning count in build output.
- Interest: waiting time on every change, broken releases.

### Documentation and knowledge debt
Missing or wrong README and setup steps, undocumented decisions (no ADRs), tribal knowledge on hotspots, outdated API docs.
- Measure: time for a fresh clone to build and test following the README, files with a single author, docs older than the code they describe.
- Interest: onboarding time, wrong assumptions in changes.

### Operational and observability debt
Missing logs, metrics or traces on critical paths, alerts without runbooks, configuration scattered or hard-coded, missing feature flags for risky areas, data migrations done by hand.
- Interest: time to detect and diagnose incidents, risky deploys.

### Data and schema debt
Denormalized or overloaded columns, missing constraints, enum values encoded as free strings, schema and code out of step, migrations that cannot run backwards.
- Interest: data quality bugs, risky migrations. Changes here almost always need expand-contract (see `refactoring-playbook.md`).

## Intent (optional, for the conversation)
| | Deliberate | Inadvertent |
|---|---|---|
| **Prudent** | "Ship now, refactor after the release" (should have a ticket) | "Now we know how it should have been designed" |
| **Reckless** | "No time for tests" | "What is layering?" |

Deliberate prudent debt is a valid decision: record it as accepted when it is documented, and check that its repayment trigger has not passed.

## Not debt
- Style and naming preferences already allowed by the project's linters.
- Old but stable code that nobody needs to change (cold debt): monitor, do not schedule.
- Missing features. Bugs: they are defects, hand them to **code-analysis** / **fix-implementation**.
