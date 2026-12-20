# Vulnerable dependencies and dependency health

A **vulnerable dependency** item says: this exact version of this package has a published advisory, this is how it gets into the build, and this is whether the project reaches the vulnerable code. CWE-1395 (dependency on a vulnerable third-party component) or the advisory's own CWE · OWASP **A06:2021** Vulnerable and Outdated Components / **A03:2025** Software Supply Chain Failures.

## Tools per ecosystem

Use the project's configured tool first (Dependabot alerts, Snyk, Renovate vulnerability alerts, a CI audit step). Otherwise:

| Ecosystem | Audit | Why is it here (dependency path) | Notes |
|---|---|---|---|
| npm / Yarn / pnpm | `npm audit --omit=dev --json` · `yarn npm audit` (Berry) / `yarn audit` (v1) · `pnpm audit --prod` | `npm explain <pkg>` · `yarn why <pkg>` · `pnpm why <pkg>` | Audit reads the lock file; without one it has to resolve versions first |
| Python | `pip-audit -r requirements.txt` · `pip-audit` (current env) · `uv pip compile` + `pip-audit -r` | `pipdeptree -r -p <pkg>` | `pip-audit` on a requirements file may need to resolve; prefer hashed / compiled requirements |
| Go | `govulncheck ./...` | `go mod why -m <module>` | Reports only vulnerabilities whose functions are **called**: reachability for free |
| Rust | `cargo audit` · `cargo deny check advisories` | `cargo tree -i <crate>` | `cargo deny` also checks licenses, bans and sources |
| Ruby | `bundle audit check --update` | read `Gemfile.lock` (indented specs show the parent) | |
| PHP | `composer audit` | `composer why <pkg>` | |
| .NET | `dotnet list package --vulnerable --include-transitive` | `dotnet nuget why <project> <pkg>` | |
| Java / Kotlin | OWASP Dependency-Check (`mvn org.owasp:dependency-check-maven:check`, Gradle `dependencyCheckAnalyze`) | `mvn dependency:tree -Dincludes=<g>:<a>` · `gradle dependencyInsight --dependency <a>` | Dependency-Check matches by CPE: expect false positives, confirm the coordinates |
| Swift, Dart, Elixir, others | `osv-scanner` on the lock file (`Package.resolved`, `pubspec.lock`, `mix.lock`) | the lock file | |
| Any / containers | `osv-scanner scan source -r .` · `trivy fs .` · `grype dir:.` · `trivy image <img>` | — | Image scans include OS packages of the base image |

Without any tool installed, `python3 scripts/supply_chain_scan.py <repo> --osv` queries https://osv.dev for every exact version it found in lock files and pinned requirements. It returns advisory ids only: open `https://osv.dev/vulnerability/<id>` for the affected ranges, fixed versions and severity.

All of these send package names and versions to a public service. Ask before the first network use if it is not already allowed; never upload source code.

## Triage of each advisory

Record for each one:

1. **Id and source**: CVE, GHSA, OSV, RUSTSEC, PYSEC… Group aliases of the same flaw into one item.
2. **Installed version** (from the lock file, with `file:line`) and **affected range**.
3. **Fixed version**: the lowest version that fixes it on the same major line, and the lowest overall. "No fix available" is a fact to report, with the mitigation.
4. **Path**: direct, or transitive through `a → b → vulnerable`. For a transitive one, say whether upgrading the direct parent pulls the fix in.
5. **Scope**: runtime (ships in the product), or dev / test / build only. Build-only tools that process untrusted input (bundlers on user uploads, linters in a shared CI) still count as runtime for that input.
6. **Reachability**: is the vulnerable function or feature used? Evidence, in order of strength: a tool that checks call graphs (`govulncheck`, some commercial tools); your own search for the affected API (`grep -rn "yaml.load(" src/`) with `file:line`; the feature being configured on or off. Say **reachable**, **not reachable** (with what you searched), or **unknown**.
7. **Exposure**: can an attacker reach that code (public endpoint, file upload, message queue) or only trusted operators?

## Severity

Start from the advisory: CVSS ≥ 9.0 `critical`, 7.0–8.9 `high`, 4.0–6.9 `medium`, below 4.0 `low`. If the advisory has no score, use the impact in `references/severity-rubric.md`. Then adjust, and write why:

| Adjustment | When |
|---|---|
| **+1 level** (max critical) | listed in the CISA Known Exploited Vulnerabilities catalog, public exploit, or high EPSS, **and** reachable from exposed input |
| **−1 level** | shown **not reachable**, or dev/test/build only and not shipped |
| **−2 levels** (min low) | both of the above |
| no change | reachability unknown: keep the advisory severity and set confidence `possible`, saying what to check |

Confidence: `confirmed` when a tool or your trace shows the call path; `likely` when the API is used but you did not trace the input; `possible` when you only know the version is affected.

## Upgrade path

Give the **smallest safe change**:
- Direct dependency: bump to the lowest fixed version; flag a major bump and link the changelog / migration notes if you read them.
- Transitive: first try upgrading the direct parent; otherwise force the version with the ecosystem's mechanism and say it should be removed once the parent catches up:

| Ecosystem | Force a transitive version |
|---|---|
| npm | `"overrides"` in `package.json` · Yarn `"resolutions"` · pnpm `"pnpm": {"overrides"}` |
| Python | a constraints file (`-c constraints.txt`) or `[tool.uv] constraint-dependencies` / Poetry: add it as a direct dependency |
| Go | `go get <module>@<fixed>` (minimal version selection keeps the higher one) |
| Rust | `cargo update -p <crate> --precise <ver>` if semver-compatible; `[patch.crates-io]` otherwise |
| Maven / Gradle | `<dependencyManagement>` · Gradle `constraints { }` or a platform |
| .NET | direct `PackageReference`, or Central Package Management with `CentralPackageTransitivePinningEnabled` |
| PHP / Ruby | require the fixed version directly (`composer require x/y:^1.2.3`, `bundle update --conservative <gem>`) |

- No fix: mitigation (disable the feature, validate input before it reaches the library, WAF rule), an alternative package, or a vendored patch; and an expiry date for the exception.
- Malicious packages (`MAL-` ids, GHSA malware): not an upgrade. Remove, rotate every secret the installing machines could read, and see `references/suspicious-packages.md`.

## Dependency health

Report only with evidence, as `DH` items (usually `low`–`medium`; `high` when it blocks a security fix):

| Smell | Evidence to collect | CWE |
|---|---|---|
| Unmaintained | last release date, archived repository, open security issues with no answer | 1104 |
| Far behind | installed vs latest major; for security-relevant libraries (crypto, auth, parsers, HTTP, ORM) say whether the installed line still gets fixes | 1104 |
| End-of-life runtime or framework | runtime version in CI / Dockerfile / `engines` / `python_requires` vs the vendor's EOL date | 1104 |
| Duplicate purpose | two libraries for the same job (two HTTP clients, two date libraries, lodash and underscore) | — |
| Unused / undeclared | declared but never imported (search the imports); imported but only present transitively | — |
| Multiple versions of one package | the lock file has several majors of the same package (bundle size, inconsistent fixes) | — |

Never state a release date or an EOL date you did not read; write "not checked" instead.
