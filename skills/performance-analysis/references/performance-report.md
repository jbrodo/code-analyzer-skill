# Performance report

This extends `report-format.md` (same conventions: paths relative to the repository root with line numbers, minimal unified diffs) with the measurements. Items are numbered `P1…Pn` in descending **measured** impact.

## Template

```markdown
## Summary
<2–4 sentences: what was slow, the main cause, the overall before → after result against the target.>

**Target:** <metric and threshold, e.g. "p95 of GET /reports under 300 ms at 20 req/s">   **Result:** met | not met | partially met
**Scope:** <endpoint / job / query / files>   **Language(s):** <…>   **Database:** <engine + version or "none">
**Workload:** <input, data volume, concurrency, cache state>   **Environment:** <machine, runtime and DB versions, flags>
**Tools run:** <profilers, benchmarks, EXPLAIN, load tests actually executed>

| Metric | Before | After | Change | n / method |
|---|---|---|---|---|
| p50 latency | 840 ms | 95 ms | −89% (×8.8) | 15 runs each, `bench_compare.py`, CI of ratio [0.10, 0.12] |
| p95 latency | 1,310 ms | 140 ms | −89% | same |
| Queries per request | 202 | 2 | −99% | ORM query log |
| Peak RSS | 410 MB | 120 MB | −71% | `/usr/bin/time -v` |

## Bottlenecks and changes

### P1 — <short title> · <severity> · measured
- **Where:** `path/to/file.ext:LINE[-LINE]` (function)
- **Evidence:** <profile share ("62% of CPU samples in `build_index`"), plan node with actual time and rows, query count, excerpt ≤ 10 lines>
- **Cause:** <why it is slow: complexity, N+1, full scan, lock, allocation…>
- **Change:** <minimal diff, index DDL, configuration>
- **Before → after:** <the numbers for this change alone, with method and n>
- **Behaviour unchanged:** <tests run, golden output, property test>
- **Guard:** <benchmark threshold, query-count assertion, plan test, or "none">
- **Trade-offs:** <memory, write cost, cache staleness, complexity>

### P2 — …

## Estimated, not measured
| Id | Where | Suspected bottleneck | Estimated gain | How to measure |
|---|---|---|---|---|

## Not checked / limits
<Missing production data, smaller dataset than production, noisy machine, no access to the database, cold vs warm cache. State how each limit can change the numbers.>

## Next steps
<Ordered list, highest value first. At most 5. Include proposed migrations or configuration changes that need approval.>
```

## Conventions
- Severity uses `severity-rubric.md` adapted to impact: `critical` = outage, timeouts or OOM on a common path; `high` = misses the SLO or target on a common path, or grows super-linearly with data that is growing; `medium` = measurable waste on a hot path; `low` = small constant-factor gain. Do not report `low` items unless asked.
- Label every item **measured** or **estimated**. For plan interpretation and profiling, cite the supplied plan or observed baseline and omit unavailable comparisons. A measured improvement requires before and after numbers from the same method.
- Quote raw evidence: profiler output lines, plan lines, query logs. Never round away the noise: give `n` and the spread.
- Paste the before/after table from `bench_compare.py table` and run `bench_compare.py verify` on the finished report (see `measurement-method.md`, section 5). Add a line under *Not checked / limits* with its result, e.g. "`verify`: 18 figures checked, 0 untraced".
- When a change was tried and did not help, list it in one line ("tried X: no significant change, reverted") so nobody tries it again.
