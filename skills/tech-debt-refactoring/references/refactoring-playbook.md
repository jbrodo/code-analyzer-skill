# Refactoring playbook

Refactoring changes structure without changing behaviour. Every step is small, leaves the build green and can ship on its own.

## 1. Safety net before any change
- **Existing tests**: run them; check that they cover the code you will move (coverage for the file, or a deliberate break to see a test fail).
- **Characterization tests** (golden master): when behaviour is undocumented, record what the code does today for a range of inputs (including odd ones) and assert exactly that, bugs included. Fix bugs later, as separate changes.
  - Tools: approval / snapshot testing (`ApprovalTests` for Java, C#, Python, JS and more; `jest` snapshots; `syrupy` or `pytest-snapshot`; `insta` for Rust; `go-snaps` or golden files under `testdata/` for Go), property-based tests (`hypothesis`, `fast-check`, `jqwik`, `proptest`, `FsCheck`).
- **Seams**: if code cannot be tested because it constructs its dependencies, first add a seam (parameter, constructor injection, interface extraction) with a purely mechanical change.
- For services: contract tests or recorded request/response pairs at the boundary.

## 2. Refactorings for code debt
| Problem | Refactoring | Notes |
|---|---|---|
| Long function | Extract function, split phase, replace temp with query | Name each piece after what it does, not how |
| High complexity, deep nesting | Guard clauses, decompose conditional, replace nested conditional with table or polymorphism | Measure complexity before and after |
| Switch on type repeated | Replace conditional with polymorphism, or an exhaustive enum / sealed type match | Exhaustiveness checks catch missed cases |
| Long parameter list, data clumps | Introduce parameter object, preserve whole object | Value objects can carry validation |
| Primitive obsession | Replace primitive with value object / newtype / enum | Start at the boundary where values enter |
| God class | Extract class by responsibility, move method, move field | Use `git log` co-change to find natural seams |
| Duplicated code | Extract shared function; consolidate after comparing diverged copies | Decide which copy is right; diverged copies may hide a bug: hand it off |
| Feature envy | Move method to the data it uses | |
| Dead code | Delete (version control remembers) | Confirm with coverage, logs or feature flags that it is unreachable |
| Global or shared mutable state | Pass explicitly, encapsulate, make immutable | Often the seam for testing |

## 3. Strategies for large-scale change
| Strategy | Use when | Steps |
|---|---|---|
| **Strangler fig** | Replacing a module, subsystem or legacy service gradually | Put a routing layer (facade, proxy, router) in front; move one capability at a time to the new code; route traffic per capability; delete the old part when unused |
| **Branch by abstraction** | Swapping a widely used internal component (ORM, HTTP client, storage) on trunk | Introduce an abstraction over current uses; move callers to it; build the new implementation behind it; switch (with a flag); remove the old one and, if useless, the abstraction |
| **Parallel change (expand-contract)** | Changing an interface, schema or wire format with consumers you cannot update atomically | Expand: add the new form alongside the old; migrate consumers and data; contract: remove the old form. Each phase is a separate deploy |
| **Mikado method** | A change that fails in many places at once | Try the goal change; note the prerequisites that break; revert; do the leaf prerequisites first; repeat until the goal change is trivial |
| **Feature flags / dark launch** | Behaviour of the new path must be validated in production | Run both paths, compare results (shadow / scientist pattern), switch when equal, remove the flag |
| **Dependency upgrade in steps** | Several majors behind | One major at a time; fix deprecation warnings at each step before the next; read the migration guide; use codemods when they exist |

Rewrites from scratch: only when the platform is dead (no runtime, no vendor), and even then deliver it as a strangler fig with a running old system.

## 4. Mechanical refactoring tools
Prefer tools that change code with semantics rather than search and replace:
- IDE refactorings: IntelliJ / Rider / Android Studio, Visual Studio, VS Code language servers (rename, extract, move, inline, change signature).
- Python: `rope`, `libcst` codemods, `bowler`; `pyupgrade`, `ruff --fix` for modernization.
- JS/TS: `jscodeshift`, `ts-morph`, `ast-grep`, framework codemods (React, Next.js, Angular `ng update`).
- Java/Kotlin: OpenRewrite recipes (framework and Java version upgrades), Error Prone refactorings.
- C#: Roslyn analyzers with code fixes, `dotnet format`, .NET Upgrade Assistant.
- Go: `gopls rename`, `gofmt -r`, `go fix`, `eg`. Rust: `rust-analyzer` assists, `cargo clippy --fix`, `cargo fix --edition`.
- PHP: Rector. Ruby: `rubocop -a`, Synvert. Swift: Xcode refactorings, `swift-format`.
- Any language: `ast-grep`, Comby, Semgrep autofix for structural search and replace.
Review every automated change; run the full test suite after it.

## 5. Executing a step
1. Run the safety net: green before starting.
2. Apply one refactoring. Keep public behaviour, error messages and side effects identical.
3. Run the tests (the fast subset while working, the full suite before committing).
4. Commit with a message that says it is a refactoring (`refactor:` if the project uses Conventional Commits) and nothing else.
5. If a test changes outcome, stop: either the refactoring changed behaviour (undo it) or the test found a hidden dependency (record it and re-plan).

## 6. Guards against regression
After the debt is paid, keep it paid: a lint rule with a threshold (complexity, file length, banned import), an architecture test (ArchUnit, import-linter, dependency-cruiser, deptrac), `dependency_graph.py --fail-on-cycles` in CI, a coverage floor for the module, dependency update automation (Dependabot, Renovate) with a policy.
