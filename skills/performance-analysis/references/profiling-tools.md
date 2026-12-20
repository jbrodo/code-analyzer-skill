# Profiling and benchmarking tools

Prefer the tools the project already uses. Install nothing heavy without asking. Sampling profilers are safer than instrumenting ones on real workloads: lower overhead, fewer distortions.

## By language

| Language | CPU profiler | Memory / allocations | Benchmark harness | Notes |
|---|---|---|---|---|
| Python | `py-spy record -o out.svg -- python app.py` (sampling, attaches to running processes), `cProfile` + `snakeviz`/`pstats`, `scalene` (CPU + memory), `pyinstrument` | `tracemalloc`, `memray`, `scalene` | `pytest-benchmark`, `timeit`, `pyperf` | GIL: threads do not parallelize CPU work; use processes or native code |
| JavaScript / TypeScript (Node) | `node --cpu-prof`, `node --prof` + `--prof-process`, `0x`, `clinic flame` / `clinic doctor` | `--heap-prof`, heap snapshots in Chrome DevTools, `clinic heapprofiler` | `tinybench`, `vitest bench`, `mitata`, `benchmark.js` | event-loop lag: `clinic doctor`, `perf_hooks.monitorEventLoopDelay` |
| Browser frontend | DevTools Performance panel, Lighthouse, React Profiler | DevTools Memory panel | Lighthouse CI, WebPageTest | Core Web Vitals: LCP, INP, CLS |
| Java | async-profiler (flame graphs, CPU, alloc, lock), Java Flight Recorder + JDK Mission Control | JFR allocation events, heap dumps + Eclipse MAT | JMH | warm up the JIT; avoid `System.nanoTime` loops as benchmarks |
| Kotlin | same as Java (JVM); Android Studio profiler | same as Java | JMH (`kotlinx-benchmark`) | coroutines: watch for blocking calls on `Dispatchers.Default` |
| C# / .NET | `dotnet-trace`, `dotnet-counters`, PerfView, Visual Studio profiler | `dotnet-gcdump`, `dotnet-dump`, allocation tracking | BenchmarkDotNet (`[MemoryDiagnoser]`) | release build; tiered JIT warm-up |
| Go | `pprof` (`go test -cpuprofile`, `net/http/pprof`, `go tool pprof -http=:0`) | `-memprofile`, heap profile, `GODEBUG=gctrace=1` | `go test -bench=. -benchmem -count=10` + `benchstat` | `go tool trace` for scheduler and blocking; mutex and block profiles |
| Rust | `perf` + `cargo flamegraph`, `samply` | `dhat`, `heaptrack`, `bytehound` | Criterion, `divan`, `cargo bench` | `--release` with debug symbols (`debug = true` in profile) |
| C / C++ | `perf record -g` + flame graphs, VTune, Instruments (macOS), `gprof` | `heaptrack`, Valgrind `massif`, `dhat` | Google Benchmark, nanobench | build with `-O2 -g -fno-omit-frame-pointer` |
| PHP | Xdebug profiler + KCachegrind, Blackfire, SPX, Tideways | Blackfire, `memory_get_peak_usage` | PHPBench | OPcache enabled when measuring |
| Ruby | `stackprof`, `rbspy`, `vernier` | `memory_profiler`, `derailed_benchmarks` | `benchmark-ips` | Rails: `rack-mini-profiler`, Bullet for N+1 |
| Swift | Instruments (Time Profiler, Allocations, Leaks) | Instruments | `XCTest` `measure {}`, `swift-benchmark` | release configuration |
| Shell | `time`, `hyperfine`, `bash -x` with `PS4='+ $(date +%s.%N) '` | `/usr/bin/time -v` (max RSS) | `hyperfine --warmup 3` | process spawning in loops is the usual cost |
| SQL | see `database-performance.md` | — | repeated `EXPLAIN ANALYZE`, `pgbench`, `sysbench` | production-like data |

## System level (any language)
- **Linux**: `perf top`, `perf record -g`, `perf stat` (cycles, cache misses), `pidstat`, `vmstat 1`, `iostat -x 1`, `sar`, `strace -c` / `ltrace` (syscall counts), `bpftrace` / BCC tools (`offcputime`, `biolatency`, `tcplife`), `/usr/bin/time -v`.
- **macOS**: Instruments, `sample <pid>`, `fs_usage`, `vm_stat`.
- **Windows**: Windows Performance Recorder/Analyzer, PerfView, Resource Monitor.
- **Containers**: CPU throttling (`cpu.stat` `nr_throttled`), memory limits, `docker stats`.

## Load testing
`k6`, `wrk` / `wrk2` (constant rate, correct latency under coordinated omission), `vegeta`, `hey`, `locust`, `Gatling`, `JMeter`. Use a constant arrival rate when measuring latency; closed-loop tools understate tail latency when the server slows down. Never point a load test at a system you do not own or were not given permission to test.

## Distributed tracing and APM
OpenTelemetry traces, Jaeger, Zipkin, and vendor APMs show per-span time across services. Use them to find which service and which span holds the time, then profile that service.

## Repository script
`python3 scripts/bench_compare.py` (stdlib only):
- `run --name <label> --runs N --warmup W --out file.json -- <command>`: times a command N times after W warm-up runs, saves samples, summary, peak RSS and environment.
- `compare before.json after.json [--threshold 0.05] [--higher-is-better] [--fail-on-regression] [--json]`: median change, p95, bootstrap 95% CI of the ratio, Mann-Whitney p-value, verdict and warnings. Also reads plain files with one number per line.
