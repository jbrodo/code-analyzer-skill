# RCA techniques

## Reading stack traces
| Language | Where the useful frame is | Cause chain |
|---|---|---|
| Python | Bottom of the traceback is the raise point; read upward to the first frame in project code | "The above exception was the direct cause…" / "During handling…" |
| Java / Kotlin | Top line is the exception; first `at com.yourco…` frame is usually the fault | Innermost `Caused by:` is the origin; `... N more` frames are shared with the outer trace |
| C# | First frame in your namespace; async traces include `--- End of stack trace from previous location ---` | `InnerException`, `AggregateException.InnerExceptions` |
| JavaScript / TS | First non-`node_modules` frame; enable source maps (`--enable-source-maps`) to get TS lines | `error.cause`; async traces truncated — use `--async-stack-traces` (default on recent Node) |
| Go | Panic: the goroutine that panicked is printed first; `GOTRACEBACK=all` for all goroutines | Errors have no traces: follow the wrapped message chain (`%w`) |
| Rust | `RUST_BACKTRACE=1`/`full`; first frame in your crate after `core::panicking` | `anyhow` "Caused by:" list |
| C / C++ | Core dump in `gdb`/`lldb` (`bt`, `frame N`, `info locals`); ASan reports the access and the allocation/free stacks | — |
| Ruby | First line not in gems; `Rails.backtrace_cleaner` hides framework frames | `cause` |
| PHP | `#0` is innermost; check `getPrevious()` | `getPrevious()` |
| Swift | Crash logs symbolicated with dSYM; `EXC_BAD_ACCESS` → memory/unwrap | — |

## Differential debugging
Hold everything constant except one dimension and alternate between good and bad: input data (shrink with delta debugging), code version (bisect), configuration/env vars, dependency versions (lock-file diff), machine/OS/arch, time/date/time zone/locale, data volume, concurrency level. The first dimension whose change flips the result contains the cause.

## git bisect
```bash
git bisect start <bad-sha> <good-sha>
git bisect run sh -c '<build> || exit 125; <test command that exits 0 on good, 1 on bad>'   # exit 125 = skip commit
git bisect log; git bisect reset
```
Skip only when an unrelated prerequisite prevents testing. If the build itself is the symptom, use it as the test. When skipped revisions leave multiple possible first bad commits, report the candidate range and the missing evidence.
Bisect points to the commit that *exposed* the bug; check whether it introduced the fault or only the trigger.

## The 5 whys (with a stop rule)
Ask why repeatedly; at each level require evidence. Stop when the answer is something the team controls and that, if changed, would prevent the whole class of failure. Avoid ending at "human error" — ask why the system allowed it.

## Fishbone categories for software
Code (logic, contracts) · Data (unexpected input, migrations, corrupt state) · Dependencies (library/runtime upgrades, API changes) · Configuration (env vars, flags, secrets, infra) · Environment (OS, network, DNS, clocks, resources) · Concurrency (ordering, races) · Process (missing tests, review, deploy procedure).

## Non-deterministic failures (heisenbugs, flaky tests)
| Category | Signs | How to confirm |
|---|---|---|
| Concurrency / race | Fails under load or parallel tests, disappears with logging | Race detectors (`go test -race`, TSan, Helgrind), stress loops, inject sleeps at suspected points |
| Test order dependence | Passes alone, fails in suite | Run in random order (`pytest -p randomly`, `--order random`, JUnit `MethodOrderer.Random`), bisect the test order |
| Time | Fails at midnight, month end, DST, in other time zones, after N seconds | Freeze/fake clock, run with `TZ=…` and different dates |
| Shared state | Global singletons, caches, DB rows, temp files reused | Isolate per test, fresh DB/transaction rollback |
| External services | Network timeouts, rate limits, eventual consistency | Record/replay, fakes, check retries and timeouts |
| Resource limits | Fails on CI machines, large inputs | Check memory/FD/disk limits, `ulimit`, container limits, OOM killer logs (`dmesg`) |
| Uninitialized / undefined behaviour | Different results per build or optimization level | Sanitizers (ASan/UBSan/MSan), Valgrind, Miri |
| Floating point / hashing order | Results differ across platforms or runs | Fix seeds, sort before comparing, tolerance in asserts |

## Performance regressions
Measure first (profiler, not guesses): CPU profile (py-spy, async-profiler, pprof, perf, dotnet-trace, Chrome DevTools), allocation profile, DB query log/`EXPLAIN`, then compare profiles of good vs bad version. Look for: new N+1 queries, removed index or cache, larger payloads, algorithmic change, lock contention, GC pressure.

## Memory leaks
Take two heap snapshots under the same workload some time apart and diff retained objects (tracemalloc, Chrome heap snapshot, `jcmd GC.heap_dump` + Eclipse MAT, dotnet-gcdump, Instruments). Usual culprits: unbounded caches/maps, listeners/callbacks never removed, closures retaining large objects, thread-locals, goroutines/tasks stuck forever.
