# ADI method: metrics, formulas and implementation choices

Source: R. Roveda, F. Arcelli Fontana, I. Pigazzini, M. Zanoni, *Towards an Architectural Debt Index*, 44th Euromicro SEAA, 2018, pp. 408–416, doi:10.1109/SEAA.2018.00073. Open access at https://boa.unimib.it/handle/10281/215588. Smell definitions and thresholds follow Arcan, the tool the index was built into (Arcelli Fontana et al., *Arcan: a tool for architectural smells detection*, ICSA 2017).

## 1. Architectural smells (inputs)

| Smell | Unit in the paper | Unit here | Detection | Raw severity (paper §IV-A1) | Affected vertices (`w`) |
|---|---|---|---|---|---|
| **Cyclic Dependency (CD)** | classes and packages, several shapes | modules (package/namespace/directory) | strongly connected component with ≥ 2 modules | `NumberOfElementsInCD × min n_occ(e)` over the edges of the shortest cycle; `n_occ(e)` = number of import statements behind edge `e` | the modules of the component |
| **Hub-Like Dependency (HL)** | classes and packages | modules | fan-in > median fan-in, fan-out > median fan-out, and `|fan-in − fan-out| < (fan-in + fan-out) / 4` (medians over connected modules) | `TotalNumberOfDependencies` = fan-in + fan-out | the hub and all its neighbours |
| **Unstable Dependency (UD)** | packages | modules | more than 30 % (`--ud-ratio`) of the module's dependencies point to modules with higher instability `I = Ce / (Ca + Ce)` | `NumberOfUnstableDependencies` | the module and the less stable targets |
| **Implicit Cross-Package Dependency (ICPD)** | files, across versions | files, from `git log` | two files in different modules changed together in ≥ 3 commits (`--min-support`) with confidence ≥ 0.5 (`--min-confidence`, co-changes / changes of the less changed file), no import between their modules, commits with > 30 files ignored | not scored in the paper; here the number of common commits | the two files |

ICPD is outside the index by default, as in the paper ("captured through history"). `--icpd-in-index` adds it with the raw severity above; say so when you use it.

## 2. Metrics

| Metric | Definition | Range |
|---|---|---|
| **Severity score** | `quantile(raw severity)` against the reference values of the same smell type | [0, 1] |
| **PageRank** | Brin–Page PageRank on the "depends on" graph, damping `d = 0.85`, dangling mass spread uniformly. For a smell with several vertices the **maximum** over its modules (for ICPD, over the two files' modules). Scaled by the number of modules N so the mean is 1 | ≥ 0 |
| **PageRank score** | `quantile(PageRank)` against the reference module PageRanks | [0, 1] |
| **ASIS** (Architectural Smell Impact Score) | `Severity score × PageRank score`: how severe the smell is, weighted by how central the code it touches is | [0, 1] |
| **History** | trend of the number of affected vertices since the previous version: decreasing `0.5`, stable `1`, increasing `2` (values set "intuitively" in the paper). New smells and single-version runs use `1` | {0.5, 1, 2} |
| **w(AS)** | number of unique vertices in the smell's affected subgraph | ≥ 2 |
| **W** | number of unique vertices affected by at least one smell in the index | ≥ 0 |
| **ADI** | `Σ ASIS × w × History / W` | ≥ 0; not bounded by 1 |
| **Contribution** | the smell's term `ASIS × w × History / W`; contributions sum to the ADI | ≥ 0 |
| **ADI share of a module** | each smell's contribution split evenly over its vertices, summed per module | ≥ 0 |
| **Score 1–5** (Eq. 5) | quintile of the ADI in the reference ADI distribution: ≤ 0.2 → 1, ≤ 0.4 → 2, ≤ 0.6 → 3, ≤ 0.8 → 4, else 5 (5 = most debt). Needs ≥ 5 reference projects | 1–5 |

History matching (paper §IV-B): a smell in the current version continues one in the previous version when it has the same type and, for CD, one component contains the other (equal, extended or shrunk); for HL and UD, the same central module. When several candidates match, the one with the largest overlap wins. Previous smells with no match are listed as **resolved**.

Reading the ADI: because each term is divided by W, many small, peripheral smells spread over a large graph give a lower ADI than a few large smells on central modules. In the paper's evaluation two projects with about 390 smells each scored 1 and 2, while a project with about 21,000 smells scored 5.

## 3. Implementation choices (read before comparing with Arcan results)

| Topic | Paper | Here | Why |
|---|---|---|---|
| Languages and graph | Java bytecode (BCEL), class and package level | source imports for Python, JS/TS, Java, Kotlin, C#, Go, Rust, PHP, Ruby, Swift, C/C++, module level only | language-agnostic, read-only, no build needed |
| Quantile reference | 109 Qualitas Corpus projects | this project by default; `--reference` for an external one built with `--build-reference` | the corpus values are not published with the paper |
| Quantile function | "the quantile associated to x in the reference dataset" | mid-distribution quantile `(#below + ½ #equal) / n` | a lone smell gets 0.5 instead of 1 when the reference is the project itself |
| PageRank values | raw PageRank | PageRank × N | raw values shrink with graph size and could not be compared across projects |
| CD granularity | each cycle, scored per edge | one smell per strongly connected component, severity on its shortest cycle | the number of elementary cycles can grow exponentially; components are stable between versions |
| `w` and `W` | text says "dependencies" and then "the number of unique vertices" | unique vertices | the paper equates the two; vertices keep `w ≤ W` |
| History weight of a new smell | not stated | 1 | no trend can be measured |
| ICPD | detected on files across versions, not scored | co-change support and confidence from `git log` | stated thresholds are configurable |

Thresholds and weights are parameters, not truths: the paper calls the History weights intuitive and asks for validation. When the user's organization has its own values, pass them and record them in the report.

## 4. Known limits
- Edges are found by pattern matching. Dynamic imports, dependency injection by name, reflection, generated code and build-time wiring are not seen; aliases can be missed. Validate the top smells in the source.
- Module-level analysis hides class-level cycles and hubs inside a module; those are code smells for smell-and-security-check.
- Only four smell types, as in the paper. Layer violations, god components and other architectural smells from smell-and-security-check do not enter the index; list them next to it.
- The index ignores size (LOC) on purpose, as in the paper.
- ICPD needs a full history: shallow clones, squashed merges and vendored code distort co-change counts.
