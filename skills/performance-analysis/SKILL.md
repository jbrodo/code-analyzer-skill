---
name: performance-analysis
description: Find and fix performance bottlenecks and slow database queries in any programming language, with evidence and measurements taken before and after every change. Covers CPU hot paths, algorithmic complexity, memory and GC pressure, I/O and network latency, lock contention, N+1 queries, missing indexes and bad query plans. Use when code, an endpoint, a job, a page or a query is slow, uses too much CPU or memory, times out, does not scale, or regressed, or when asked to profile, benchmark, optimize, or read an EXPLAIN plan.
---

# Performance analysis

Find where time and resources actually go, fix the few places that matter, and **prove the gain with numbers taken before and after** on the same workload. An optimization without a baseline measurement is a guess; a claim without an after measurement is a hope.

Related skills: a confirmed correctness bug goes to **code-analysis** or **root-cause-analysis**; a large refactor to **fix-implementation**; a regression that appeared after a deploy follows the timeline method of **root-cause-analysis** and comes back here for the measurement.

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
- For a command or script use `python3 scripts/bench_compare.py run --name before --runs 15 --warmup 3 --out before.json -- <command>`. It records samples, median, p95, spread, peak RSS and the environment.
- Record the environment (machine, versions, data size, cache state, flags). Save the raw numbers: they are evidence in the report.
- If the measurement is noisy (coefficient of variation above 10%), fix the noise first (more runs, isolate the machine, fixed input) before drawing conclusions.

### 4. Locate the bottleneck with a profiler, not intuition
- Profile the real workload: CPU sampling profile and flame graph first, then allocation/memory, I/O and lock profiles if CPU does not explain the time. Wall-clock time much larger than CPU time means waiting: I/O, network, database, locks or sleeps.
- For a request or job, break the time down by span or phase (application code, database, external calls, serialization, queueing). Optimize the largest share first: Amdahl's law caps the gain at the share of time the code takes.
- For database time, collect the **slow queries** (slow query log, `pg_stat_statements`, Performance Schema, Query Store, APM spans, ORM query logging) and count queries per request to catch N+1. Then follow `references/database-performance.md`: read the plan, compare estimated and actual rows, check indexes, and confirm with `EXPLAIN ANALYZE` on representative data.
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
- Run exactly the same measurement as in step 3: same command, data, machine, runs and warm-up. `python3 scripts/bench_compare.py run --name after ... --out after.json -- <command>` then `python3 scripts/bench_compare.py compare before.json after.json`. The comparison prints the median change, p95, the 95% confidence interval of the after/before ratio, a Mann-Whitney p-value and a verdict (`improved`, `regressed`, `no significant change`). It also accepts plain sample files, so numbers from JMH, `hyperfine`, `go test -bench`, a load test or repeated `EXPLAIN ANALYZE` runs can be compared too.
- For queries, compare the plans and the numbers: execution time, rows read, buffers or logical reads, and queries per request.
- A change that does not move the metric beyond the noise is reverted, however elegant. A change that improves one metric and worsens another (memory for speed, write time for read time) is reported with both numbers.
- Repeat steps 4 to 7 until the target is met or the remaining time is no longer in code you control. Stop when the target is met: say so.

### 8. Report
Use `references/performance-report.md` (it extends `references/report-format.md`). Number items `P1…Pn` by measured impact. Every item has the location with a line number, the evidence of the bottleneck (profile share, plan node, query count), the change, and the **before → after numbers with the measurement method**. Proposed but unmeasured changes are listed separately as *estimated*, never mixed with measured results.

## Rules
- No number without a measurement you ran or a source you quote. Never invent timings, plans, query counts or speedups. Estimates are labelled as estimates.
- Measure before and after on the same workload and environment; report the median and a tail percentile with the sample count, not a single run.
- Profile first, then optimize the largest share. Do not optimize code that is not on the hot path, however slow it looks.
- Correctness first: an optimization that changes results, ordering, isolation or error handling is a bug.
- Respect the scale: say the input size the gain was measured at, and how the change behaves at 10× that size.
- Do not run load tests, `EXPLAIN ANALYZE` on writing statements, index builds or cache flushes on shared or production systems without permission.
- Keep each change small and reviewable; one optimization per commit so it can be measured and reverted alone.
