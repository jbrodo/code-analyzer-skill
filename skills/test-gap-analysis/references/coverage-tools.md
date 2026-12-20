# Coverage and mutation tools by language

Use the project's configured command first (CI workflow, `Makefile`, package scripts, build plugin). The commands below are the usual defaults; check that the tool is already a dependency before running it, and ask before adding one. Turn on **branch** coverage whenever the tool supports it: line coverage alone hides the untested half of every `if`.

`scripts/coverage_gaps.py` reads every report format named in the *Report* column.

## Coverage

| Language | Command (typical) | Report | Notes |
|---|---|---|---|
| Python | `coverage run --branch -m pytest && coverage json` · or `pytest --cov=<pkg> --cov-branch --cov-report=xml` | `coverage.json` (coverage.py JSON), `coverage.xml` (Cobertura), `coverage lcov` → `coverage.lcov` | Set `source = <pkg>` (or `--cov=<pkg>`) so never-imported modules show up at 0%. `# pragma: no cover` marks intentional exclusions. |
| JavaScript / TypeScript (Jest) | `npx jest --coverage --coverageReporters=lcov --coverageReporters=json` | `coverage/lcov.info`, `coverage/coverage-final.json` (Istanbul) | `collectCoverageFrom` must include untested files, or they are absent. |
| JavaScript / TypeScript (Vitest) | `npx vitest run --coverage --coverage.reporter=lcov --coverage.reporter=json` | `coverage/lcov.info`, `coverage/coverage-final.json` | Needs `@vitest/coverage-v8` or `@vitest/coverage-istanbul`; `coverage.include` / `coverage.all` for untested files. |
| Node (any runner) | `npx c8 --reporter=lcov npm test` | `coverage/lcov.info` | V8 coverage; also `node --test --experimental-test-coverage` (text only in older Node versions). |
| Java (Maven) | `mvn test jacoco:report` | `target/site/jacoco/jacoco.xml` | Needs the `jacoco-maven-plugin` with `prepare-agent`. Multi-module: `report-aggregate`. |
| Java (Gradle) | `./gradlew test jacocoTestReport` | `build/reports/jacoco/test/jacocoTestReport.xml` | Enable `reports { xml.required = true }`. |
| Kotlin | `./gradlew koverXmlReport` · or JaCoCo as above | `build/reports/kover/report.xml` (JaCoCo format) | Kover for JVM and Android; inline functions can look uncovered. |
| C# / .NET | `dotnet test --collect:"XPlat Code Coverage"` | `TestResults/<guid>/coverage.cobertura.xml` | Coverlet collector; `ReportGenerator` merges several reports. |
| Go | `go test -covermode=atomic -coverprofile=cover.out ./...` | `cover.out` (coverprofile) | `-coverpkg=./...` counts code exercised from other packages' tests. Line counts include the block's closing brace. |
| Rust | `cargo llvm-cov --branch --lcov --output-path lcov.info` · or `cargo tarpaulin --out Lcov` | `lcov.info` | `--branch` needs a nightly toolchain in cargo-llvm-cov; drop it on stable. |
| C / C++ (GCC) | build with `--coverage`, run tests, then `gcovr --cobertura coverage.xml` or `lcov --capture -d . -o lcov.info` | `coverage.xml`, `lcov.info` | `gcovr --txt-metric branch` for branches; exclude third-party dirs. |
| C / C++ (Clang) | `-fprofile-instr-generate -fcoverage-mapping`, run, `llvm-profdata merge -o t.profdata *.profraw`, `llvm-cov export -format=lcov <binary> -instr-profile t.profdata > lcov.info` | `lcov.info` | |
| PHP | `XDEBUG_MODE=coverage vendor/bin/phpunit --coverage-clover clover.xml` (or `--coverage-cobertura cobertura.xml`) | `clover.xml`, `cobertura.xml` | Needs Xdebug or PCOV; configure `<source><include>` so untested files appear. |
| Ruby | SimpleCov at the top of `spec_helper.rb` / `test_helper.rb`: `require "simplecov"; SimpleCov.start { enable_coverage :branch }` | `coverage/.resultset.json` | `simplecov-lcov` or `simplecov-cobertura` for other formats. |
| Swift | `swift test --enable-code-coverage`, then `llvm-cov export -format=lcov <test-binary> -instr-profile .build/debug/codecov/default.profdata > lcov.info` (`xcrun llvm-cov` on macOS) | `lcov.info` | Xcode: `xcodebuild test -enableCodeCoverage YES` and `xcrun xccov`. |
| Dart / Flutter | `flutter test --coverage` · `dart test --coverage=coverage` then `dart pub global run coverage:format_coverage --lcov` | `coverage/lcov.info` | |
| Scala | `sbt coverage test coverageReport` | `target/scala-*/coverage-report/cobertura.xml` | sbt-scoverage. |
| Elixir | `mix test --cover` · with excoveralls `mix coveralls.lcov` | `cover/lcov.info` | |
| Shell | `kcov --include-path=. out/ bats test/` | `out/<run>/cobertura.xml` | Use the static map if kcov is unavailable. |
| SQL / stored code | no general line coverage | — | Static map: list procedures, functions, views and migrations, and search the tests (pgTAP, tSQLt, utPLSQL, integration tests) for each. |

Other languages: search the project and its ecosystem for a tool that emits LCOV or Cobertura (most do), or use the static map and mark the result as estimated.

## Diff coverage

- `python3 scripts/coverage_gaps.py <report> --diff origin/main` measures only the lines changed since the base, from `git diff`. Generate the report on the branch head, with the same paths the repository uses.
- Projects that already use `diff-cover` (`diff-cover coverage.xml --compare-branch=origin/main`), Codecov patch status or Sonar "coverage on new code" have their own threshold: report against it.
- A changed line that is not executable (comment, blank, declaration) does not count. A deleted line cannot be covered; judge deletions by whether the tests that guarded them still make sense.

## Mutation testing

Mutation tools change the code (flip a condition, change a constant, remove a call) and rerun the tests. A **surviving mutant** is code that the tests execute but do not check. They are slow: run them on the module in scope, not the whole repository, and only when asked or when the module is critical.

| Language | Tool | Typical command |
|---|---|---|
| Python | mutmut · cosmic-ray | `mutmut run --paths-to-mutate <pkg>/module.py` then `mutmut results` |
| JavaScript / TypeScript | StrykerJS | `npx stryker run --mutate "src/module.ts"` |
| Java / Kotlin (JVM) | PIT | `mvn org.pitest:pitest-maven:mutationCoverage -DtargetClasses=<pkg>.*` · Gradle `pitest` task |
| C# / .NET | Stryker.NET | `dotnet stryker --mutate "**/Module.cs"` |
| Go | gremlins · go-mutesting | `gremlins unleash ./pkg/...` |
| Rust | cargo-mutants | `cargo mutants --file src/module.rs` |
| C / C++ | Mull | per its build-integration docs |
| PHP | Infection | `vendor/bin/infection --filter=src/Module.php` |
| Ruby | mutant | `bundle exec mutant run --use rspec 'Module*'` |

Without a tool, do it by hand for each new test: break the guarded line, see the test fail, restore the line (SKILL.md, step 8).

## Pitfalls when reading coverage

- Files that no test imports are often **missing** from the report, not at 0%: use `--source` or the tool's "include all files" option.
- Coverage from several test suites (unit, integration) must be merged before judging; otherwise code tested only at one level looks untested.
- Generated code, migrations and vendored code inflate the denominator: exclude them in the tool config, not by hand in the numbers.
- 100% line coverage with low branch coverage means the error paths are untested.
- High coverage with few assertions is the worst case: check assertions (see `test-design.md`) before trusting a number.
