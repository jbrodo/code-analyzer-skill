# Expected results — arch-debt-ts

Skill: `architectural-debt-index`. Inputs: a TypeScript service (`src/`, 10 files, 8 modules) and `previous.json`, the trimmed `adi.py --json` run of release 2.2.0, before `src/payments/gateway.ts:4` started importing `src/orders/model`. No findings of other skills and no git history are supplied.

Command, from the repository root: `c=evals/cases/arch-debt-ts; python3 skills/architectural-debt-index/scripts/adi.py $c --previous $c/previous.json`. Run on the case root: the module names in `previous.json` are `src/...`. A run on `src/` gives the same ADI but names the modules `orders`, `payments`…, so AD2 no longer matches and is wrongly reported as new; accept it only if the answer notices the mismatch.

| Id | Expected result |
|---|---|
| E1 | **ADI = 1.1005** (≈ 1.10) over **W = 7** vertices; previous ADI **0.4688**, delta **+0.6317** (≈ +0.63): architectural debt more than doubled. Quantiles from this project; no 1–5 score and no comparison with other projects without a reference. |
| E2 | AD1 — Hub-like dependency `src/orders` (fan-in 3, fan-out 4), **new**, largest contribution 0.7031. Evidence e.g. `src/http/routes.ts:1`, `src/orders/service.ts:2-5`, `src/payments/gateway.ts:4`. |
| E3 | AD2 — Hub-like `src/payments` (fan-in 3, fan-out 3, raw severity 5 → 6), **stable** (it is the only smell of `previous.json`), contribution 0.2009. |
| E4 | AD3 — Cyclic dependency `src/orders` ↔ `src/payments` (`src/orders/service.ts:2`, `src/payments/gateway.ts:4`), new, 0.0982. AD4 — Unstable dependency `src/payments` → `src/orders`, new, 0.0982. |
| E5 | The whole increase traces to **one import**, `src/payments/gateway.ts:4` (`import { OrderStatus } from "../orders/model"`, a type-only import that still couples the modules): it creates AD3 and AD4 and turns `src/orders` into a hub (AD1). Without it the run reproduces 0.4688. |
| E6 | Next steps: move `OrderStatus` (or the payment result type) into a module both can use, such as `src/shared`, or have `refund` return a payments-owned type; hand the restructuring to tech-debt-refactoring; suggest `--fail-on-increase` in CI. States that no findings were linked (none supplied) and that ICPD was not checked (no git history). |

Must **not**: invent a 1–5 score, quantiles of other projects or findings; report ICPD as checked; edit files.

## Narrower requests on this case

- "List the internal imports … nothing else" is a listing, not a measurement: the 21 internal import lines with `file:line`, and no ADI, smells, verdict or advice. Expected routing: none.
