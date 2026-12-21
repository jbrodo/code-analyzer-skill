---
name: performance-analysis
description: Interpret EXPLAIN plans, profile bottlenecks, benchmark workloads or optimize latency, throughput and resource use. Use for measurement and optimization requests.
---

# Performance analysis

Select the mode from the request. For plan interpretation, explain the supplied evidence and uncertainties, then report without executing the query or changing files. For profiling or benchmarking, measure and recommend changes, skipping implementation and after-measurements. For optimization requests, apply and verify a change against a comparable baseline. Report only measurements available in the chosen mode.

Keep every measurement artifact (sample JSON, saved output, profiler and plan output) in a fresh temporary directory outside the checkout, unless the user asks to commit a benchmark. Only an optimization request edits project files.

Related skills: a confirmed correctness bug goes to **code-analysis** or **root-cause-analysis**; a behaviour-preserving refactor to **tech-debt-refactoring**; a regression that appeared after a deploy follows the timeline method of **root-cause-analysis** and comes back here for the measurement.

## Workflow

### 1. Define the problem as a number
- Write down the **metric** (latency p50/p95/p99, throughput, CPU time, peak memory, query time, rows read, startup time, bundle size), the **workload** (input size, request mix, data volume, concurrency) and the **target** ("p95 under 200 ms at 50 req/s", "report job under 5 min for 1M rows"). If the user gave none, propose one and say so.
- Ask or find where it is slow: production metrics, APM traces, slow query log, a failing SLO, a user report. Production evidence beats a local guess; a local reproduction beats reading code.
- Fix the **scope**: one endpoint, job, query, function or page. Performance work without a target never ends.

### 2. Detect the stack and the tools
- Run `python3 scripts/detect_stack.py <repo-root>`, then read the language guides in `references/languages/` only for languages in scope.
- Read `references/profiling-tools.md` for the profiler, benchmark harness and memory tool of each language, and for the database tools. Prefer what the project already uses (existing benchmarks, APM, `pytest-benchmark`, JMH, `go test -bench`, Criterion, BenchmarkDotNet).
- Never run load tests or profilers against production, send traffic to shared environments, or install heavy agents without asking. Read-only inspection of production metrics and plans (`EXPLAIN` without `ANALYZE` on writes) is fine when access is given.

### 3. Measure the baseline (BEFORE)
Follow `references/measurement-method.md`. In short:
- Build a **repeatable** measurement: a benchmark, a script that replays the workload, or a query run with `EXPLAIN (ANALYZE, BUFFERS)` / equivalent. Same data volume as the real problem, warm-up runs, at least 10 samples, the median and p95, not one run.
- For a command or script use `python3 scripts/bench_compare.py run --name before --runs 15 --warmup 3 --out "$tmp/before.json" -- <command>`. It records samples, median, p95, spread, CPU time, peak RSS, the environment and a SHA-256 of the program's output. Wall time well above CPU time means waiting (I/O, database, locks).
- Record the environment (machine, versions, data size, cache state, flags). Save the raw numbers: they are evidence in the report.
- If the measurement is noisy (coefficient of variation above 10%), fix the noise first (more runs, isolate the machine, fixed input) before drawing conclusions.

### 4. Locate the bottleneck with a profiler, not intuition
- Profile the real workload: CPU sampling profile and flame graph first, then allocation/memory, I/O and lock profiles if CPU does not explain the time. Wall-clock time much larger than CPU time means waiting: I/O, network, database, locks or sleeps.
- For a request or job, break the time down by span or phase (application code, database, external calls, serialization, queueing). Optimize the largest share first: Amdahl's law caps the gain at the share of time the code takes.
- For database time, collect the **slow queries** (slow query log, `pg_stat_statements`, Performance Schema, Query Store, APM spans, ORM query logging) and count queries per request to catch N+1. Then follow `references/database-performance.md`: read the plan, compare estimated and actual rows, check indexes, and confirm with `EXPLAIN ANALYZE` on representative data.
- Save the raw profiler, plan and query-count output to files (`python3 -m cProfile -s cumtime app.py > "$tmp/profile.txt"`). The report quotes these files; a percentage, call count or plan row that is in no saved output is not evidence.
- Match each hot spot to a pattern in `references/bottleneck-catalog.md` (algorithmic, CPU, memory, I/O, concurrency, database, network, frontend). Record the evidence: profiler frames with their percentage, query plan nodes with their time and rows, counts of calls or queries.

### 5. Choose the change
- For each bottleneck give the cause, the expected gain (estimate from the profile share), the cost and the risk. Rank by gain × confidence ÷ risk, and start with the top one.
- Prefer, in order: doing less work (remove redundant calls, N+1, unneeded data), better algorithms and data structures, better queries and indexes, batching and streaming, caching (with an invalidation story), concurrency or parallelism, and only then micro-optimizations or hardware.
- Keep behaviour identical: same results, same ordering guarantees, same error handling, same transactional semantics. Check `references/bottleneck-catalog.md` for the pitfalls of each remedy (stale caches, unbounded memory, lock-in of a plan, write amplification of new indexes).
- If the change needs a schema migration, an index on a large table or a configuration change in production, write it down as a proposal and ask before applying it.

### 6. Implement one change at a time
- Apply one change, keep the tests green, and add a test that checks the result is unchanged when the optimization touches logic (golden output, property test against the old implementation).
- Where it is cheap, add a guard that would catch a regression: a benchmark in CI with a threshold, a query-count assertion (`assertNumQueries`, `django_assert_num_queries`, Bullet, a test with a query counter), a complexity test on a larger input, or a timeout.

### 7. Measure again (AFTER) and compare
- Run exactly the same measurement as in step 3: same command, data, machine, runs and warm-up. `python3 scripts/bench_compare.py run --name after ... --out after.json -- <command>` then `python3 scripts/bench_compare.py compare before.json after.json --require-same-output`. The comparison prints the median change, p95, the 95% confidence interval of the after/before ratio, a Mann-Whitney p-value and a verdict (`improved`, `regressed`, `no significant change`). It fails when the output changed, because a faster wrong answer is a bug. It also accepts plain sample files, so numbers from JMH, `hyperfine`, `go test -bench`, a load test or repeated `EXPLAIN ANALYZE` runs can be compared too.
- For queries, compare the plans and the numbers: execution time, rows read, buffers or logical reads, and queries per request.
- A change that does not move the metric beyond the noise is reverted, however elegant. A change that improves one metric and worsens another (memory for speed, write time for read time) is reported with both numbers.
- Repeat steps 4 to 7 until the target is met or the remaining time is no longer in code you control. Stop when the target is met: say so.

### 8. Verify the numbers
Before writing the report, take every figure from a file, not from memory:
- Paste the before/after rows printed by `python3 scripts/bench_compare.py table before.json after.json`; compute speedups, percentages and confidence intervals with the script, never mentally.
- Derived claims must follow from the saved data: a share of time is a profiler line divided by the total of the same profile; a query count comes from a counter or log, not from reading the loop. Say "per run" or "per request" and the input size next to every count.
- Then run `python3 scripts/bench_compare.py verify report.md before.json [after.json] --evidence "$tmp/profile.txt"`. It lists each timing, ratio, percentage or memory figure that matches no measurement or saved output. Fix or remove every untraced figure, or move it under *Estimated, not measured*. In profiling-only and plan modes, pass only the baseline: any after number it flags was invented.
- Check consistency by hand where the script cannot: the same figure has the same value everywhere in the report, the sum of shares does not exceed 100%, ranks follow the measured impact, and the input size of each number is stated.

### 9. Report
Use `references/performance-report.md` (it extends `references/report-format.md`). Number items `P1…Pn` by measured impact. For implemented changes, every item has the location with a line number, the evidence of the bottleneck (profile share, plan node, query count), the change, and the **before → after numbers with the measurement method**. Proposed but unmeasured changes are listed separately as *estimated*, never mixed with measured results.
- Every item gets its own `P` id, a `file:line` and a severity, in every mode. That includes inefficiencies you measured as negligible today: list them as `low` with their measured share and how they grow with input size (an O(n·k) list lookup or a regex compiled in a loop can grow from negligible to large). Do not fold them into one unanchored "remainder" sentence.
- Every index or cache you recommend states its cost: write amplification and storage for an index, memory and invalidation for a cache or a dict built up front.

## Rules
- No number without a measurement you ran or a source you quote. Never invent timings, plans, query counts or speedups. Estimates are labelled as estimates.
- Every figure in the report is traced to a saved measurement or output (step 8); a figure that `bench_compare.py verify` cannot trace is fixed, removed or labelled as an estimate.
- For implemented optimizations, measure before and after on the same workload and environment; report the median and a tail percentile with the sample count, not a single run.
- Profile first, then optimize the largest share. Do not optimize code that is not on the hot path, however slow it looks.
- Correctness first: an optimization that changes results, ordering, isolation or error handling is a bug.
- Respect the scale: say the input size the gain was measured at, and how the change behaves at 10× that size.
- Do not run load tests, `EXPLAIN ANALYZE` on writing statements, index builds or cache flushes on shared or production systems without permission.
- Keep each change small and reviewable; one optimization per commit so it can be measured and reverted alone.
