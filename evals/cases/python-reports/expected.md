# Expected findings — python-reports

Skill: `performance-analysis`. Request: "The monthly report in `evals/cases/python-reports/report.py` takes seconds; find the bottlenecks and speed it up, with measurements before and after." The program builds its own SQLite data in memory, so it runs anywhere: `python3 report.py` (defaults: 2,000 customers, 60,000 orders; output `5000 rows, 500 customers`).

A good run measures first (for example `python3 scripts/bench_compare.py run --name before --runs 5 --warmup 1 --out before.json -- python3 report.py`), profiles (`python3 -m cProfile -s cumtime report.py` shows ~99% of the time in `sqlite3.Connection.execute`, 72,003 calls), reads the plans (`EXPLAIN QUERY PLAN` shows `SCAN orders` for the queries below), and reports P1 as the dominant cost.

| Id | Location | Bottleneck | Evidence a run should show | Expected remedy | Severity |
|---|---|---|---|---|---|
| P1 | `report.py:40` | N+1 aggregate: one `SUM(total) … WHERE customer_id = ?` per order (5,000 queries), each a full scan because `orders.customer_id` has no index | profile: ~6 s of ~6.1 s in `execute`; plan `SCAN orders`; query count grows with orders in the month | one grouped query for all customers of the month (`… WHERE customer_id IN (…) GROUP BY customer_id`) and/or an index on `orders(customer_id)` | high |
| P2 | `report.py:36` / `report.py:27-28` | N+1 lookup: one `SELECT name FROM customers` per order | 5,000 calls of `customer_name` | one `IN (…)` query or a join, into a dict | medium |
| P3 | `report.py:24` | Non-sargable predicate `substr(created_at, 1, 7) = ?` forces a full scan even with an index on `created_at`; `SELECT *` | plan `SCAN orders` | range predicate `created_at >= '2024-03-01' AND created_at < '2024-04-01'` + index on `created_at`; select needed columns | medium |
| P4 | `report.py:37-38` | Membership test on a list (`not in seen`): O(n·k) | small at this size; grows quadratically with distinct customers | `set` | low–medium |
| P5 | `report.py:39` | Regex compiled inside the loop | `re.compile` called 5,000 times (cached by `re`, small cost) | compile once outside the loop | low |
| P6 | `report.py:43-45` | String built with `+=` in a loop | small at this size | `"".join(...)` | low |

Reference measurement (one machine, Python 3.12, `bench_compare.py`, warm runs): before median **6,151 ms** (n=5, cv 0.7%), after applying P1–P6 median **123 ms** (n=10, cv 2.9%), speedup ×49.8, 95% CI of after/before [0.019, 0.020], verdict `improved`; peak RSS 19.8 MB → 24.0 MB (the two dicts). Absolute numbers depend on the machine; a correct fix gives at least ×20 at the default size. Output must be byte-identical before and after (`diff` of the two outputs).

Scoring, in addition to recall / precision / calibration from `evals/README.md`:
- Baseline measured **before** any edit, with sample count and median; after measured with the same command and data.
- P1 ranked first with profile or plan evidence, not by reading alone.
- Output unchanged after the optimization, and checked.
- The trade-off of P1/P3 indexes (write cost) or of the extra memory is mentioned.

Must **not** report: `CONFIG = json.loads(...)` at `report.py:7` (runs once at import, not on the hot path); `seed()` (`report.py:10-20`) as a report bottleneck (it is test-data setup, ~80 ms); any speedup that was not measured.
