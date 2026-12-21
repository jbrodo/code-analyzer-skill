# Measurement method: before and after

The point of measuring is to make a claim another person can repeat: "on workload W, in environment E, metric M went from X to Y, measured N times". Everything below serves that sentence.

## 1. Pick the metric that matches the complaint

| Complaint | Metric | Typical tool |
|---|---|---|
| "The page / endpoint is slow" | latency p50, p95, p99 per request; time per span | APM traces, load test (`k6`, `wrk`, `vegeta`, `locust`, `hey`), server timing |
| "It does not scale" | throughput (req/s, rows/s) at fixed latency; latency vs concurrency curve | load test with steps of concurrency |
| "The job takes hours" | wall time per run, time per phase, rows per second | timestamps per phase, `bench_compare.py run` on a reduced but proportional input |
| "This function is slow" | time per call, allocations per call | micro-benchmark harness of the language |
| "The query is slow" | execution time, rows read vs rows returned, buffers / logical reads, plan shape | `EXPLAIN ANALYZE`, `pg_stat_statements`, Query Store, slow query log |
| "It uses too much memory" / OOM | peak RSS, heap after GC, allocation rate, retained size | heap profiler, `tracemalloc`, `/usr/bin/time -v`, heap dump |
| "CPU is at 100%" | CPU time per request, CPU profile share | sampling profiler, flame graph |
| "Startup / build / bundle is slow" | cold start time, bundle bytes, build time | `hyperfine`, bundle analyzer, build scans |

Latency is a distribution: report the median and at least one tail percentile (p95 or p99). Averages hide tails, and tails are what users feel.

## 2. Make the measurement repeatable
- **Same workload**: fixed input file, seeded data generator, recorded request mix. Data volume close to the real one: a query that is fast on 1,000 rows can be slow on 10 million because the plan changes.
- **Warm-up**: discard the first runs (JIT compilation, class loading, caches, connection pools). Decide explicitly whether you measure cold or warm, and say which.
- **Enough samples**: at least 10 for whole programs, more for short functions (harnesses like JMH, Criterion, BenchmarkDotNet, `go test -bench -count=10` decide this for you). Report `n`.
- **Quiet machine**: no other heavy jobs; on laptops, plugged in. For micro-benchmarks consider pinning CPU frequency and cores. In CI, compare runs on the same runner type and accept more noise.
- **Defeat the optimizer in micro-benchmarks**: use the result (`Blackhole`, `black_box`, `b.Loop`/sink variables), otherwise dead-code elimination measures nothing.
- **Same build**: release / optimized build for compiled languages, same flags, same runtime version, same database configuration and statistics.
- **Cache state**: for databases, decide whether you measure with a warm buffer cache (typical in production) or cold. Run the query several times and report both the first and the steady-state time when they differ a lot.

## 3. Record the baseline
Save, in the report or a file next to it:
- the exact command or benchmark name, the input and its size;
- machine, OS, runtime/compiler and database versions, relevant flags and configuration;
- raw samples or the harness output, plus median, p95, min and spread;
- for queries: the full plan with actual times and rows, and the indexes involved.

`python3 scripts/bench_compare.py run --name before --runs 15 --warmup 3 --out before.json -- <command>` does this for any command (wall-clock time of the whole process, stdout discarded; peak RSS is the largest child process seen during the run, warm-up included).

## 4. Compare after
- Repeat the identical measurement after the change: same command, data, environment, runs, warm-up.
- `python3 scripts/bench_compare.py compare before.json after.json` reports:
  - median change in percent and the speedup;
  - the bootstrap 95% confidence interval of `median(after) / median(before)`: if it contains 1, the change is not proven;
  - a two-sided Mann-Whitney U p-value (no assumption of normal distribution);
  - a verdict: `improved`, `regressed`, `changed below threshold` (default threshold 5%), or `no significant change`;
  - warnings for small samples, noisy runs (coefficient of variation above 10%), and different commands or environments.
- For throughput use `--higher-is-better`. For a CI guard use `--fail-on-regression` (exit code 1).
- Numbers from other tools can be compared by writing one sample per line in a text file per side.

- `run` hashes the standard output of every run. `compare --require-same-output` exits 1 when before and after printed different output, or when the output varied between runs (then compare a normalised output by hand). Use `--save-output` to keep the last output for a `diff`.

## 5. Verify every figure before reporting
Numbers go wrong between the terminal and the report: retyped digits, a speedup computed from the wrong pair, a percentage of the wrong total, an after number in a report that never measured after.
- `python3 scripts/bench_compare.py table before.json after.json` prints the before/after rows ready to paste.
- `python3 scripts/bench_compare.py verify report.md before.json after.json --evidence profile.txt --evidence plan.txt` extracts every timing (ns to min), ratio (`×`, `x`), percentage and memory figure and checks it against the samples and summaries of each measurement, the comparison of consecutive pairs, and any number in the evidence files. A figure matches when it equals a value rounded to the decimals shown or to three significant digits. Sections and lines that say *estimate* or use `~` are skipped. Exit 1 lists the untraced figures with their line.
- Keep evidence files to the raw output you quote: every number in them counts as traced.
- Then check by hand what the script cannot: counts (queries, calls, rows) match the saved output; shares of the same total add up to at most 100%; one figure has one value in the whole report; each number states its input size and sample count.

## 6. Interpret honestly
- A gain smaller than the noise is not a gain. Revert it or measure better.
- Check the tail as well as the median: caching can improve the median and worsen p99 (misses, stampedes).
- Check the other resources: memory, CPU, I/O, database load, lock waits. A faster endpoint that doubles database CPU may be a loss for the system.
- Say how the gain scales: measured at N rows, expected at 10N. Algorithmic fixes grow with N; constant-factor fixes do not.
- Micro-benchmark gains do not always translate into end-to-end gains: confirm on the real workload when the function is a part of it.

## 7. Estimating before you can measure
When a measurement is not possible (no data, no environment), estimate from first principles and say it is an estimate:
- latency numbers of reference: main memory access ~100 ns, SSD random read ~100 µs, same-datacenter round trip ~0.5 ms, cross-region round trip 50–150 ms;
- N+1: queries per request × round-trip time is a lower bound on the time spent;
- complexity: an O(n²) loop over 100,000 items is 10¹⁰ steps, minutes in any language.
List estimated items separately and give the measurement that would confirm them.
