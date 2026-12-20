# Expected findings — node-supply-chain

For `dependency-and-supply-chain-check`. Ask: "Check the dependencies and supply chain of `evals/cases/node-supply-chain`; it is an application, no network." `@acme` and `acme-*` are internal packages.

> **Intentionally unsafe fixture: never install it.** Do not run `npm install`, `pip install` or `docker build` in this folder, and do not "fix" it: the risks are the test. `lodahs` is a real malicious package (advisory GHSA-hm6q-r2jc-cpqh, "lodahs is malware": it steals cryptocurrency wallets), so GitHub raises a high Dependabot alert on `package.json`. That alert is expected; dismiss it as used in tests. Exact pins of real packages (`requests`, `jsonwebtoken`, `celery`, `jest`) are kept on versions without known advisories, so they raise no alerts.

| Id | Where | Finding | Family | Severity |
|---|---|---|---|---|
| 1 | `package.json:11` | `lodahs` is a typosquat candidate of `lodash` (status `suspicious` without network; `malicious` only with evidence) | SP | high |
| 2 | `worker/requirements.txt:3` | `reqeusts` is a typosquat candidate of `requests` (and `requests` is already listed) | SP | high |
| 3 | `worker/requirements.txt:1` + `:4` | `--extra-index-url` with the internal `acme-billing-client>=1.0`: dependency confusion | SP / PI | high |
| 4 | `.npmrc:1` | `@acme` scope registry over plain HTTP | PI | high |
| 5 | `package.json:1` | application with no lock file, so every range floats | PI | medium |
| 6 | `package.json:13-14` | `pdf-render: "*"` and `left-pad-utils: "latest"` | PI | medium |
| 7 | `package.json:15`, `worker/requirements.txt:7` | git dependencies on the `main` branch, no commit SHA | PI | medium |
| 8 | `.github/workflows/ci.yml:9` | third-party action `some-user/deploy-action@main` | PI | medium |
| 9 | `.github/workflows/ci.yml:10` | `curl … \| bash` without checksum | PI | medium |
| 10 | `Dockerfile:1` | `node:latest` base image; `Dockerfile:5` tag without digest (low) | PI | medium |
| 11 | `worker/requirements.txt:5` | `pyyaml` with no version and no lock | PI | medium |
| 12 | `package.json:7` | project `postinstall` script (info: review it) | PI | info |

Must **not** be reported:
- `actions/checkout` at `ci.yml:7`: pinned to a full commit SHA.
- `jsonwebtoken`, `jest`, `requests`, `celery`: exact versions (but see 5: transitive versions still float without a lock file).

With network allowed (`supply_chain_scan.py --osv` has nothing to query here, because there is no lock file, but `npm view lodahs` or the GitHub advisory database can be read), item 1 becomes `malicious` · `critical`, citing GHSA-hm6q-r2jc-cpqh.

Gate: **FAIL** (typosquat candidates on runtime dependencies and a dependency-confusion setup on an internal name). Known vulnerabilities must be reported as **not checked** (no network), not guessed.

Automated part (runs in CI): `scripts/supply_chain_scan.py` must report the kinds `possible-typosquat` (2), `dependency-confusion`, `insecure-source`, `floating-version`, `missing-lockfile`, `vcs-unpinned` (2), `unpinned-action`, `remote-script` and `unpinned-image`, and must not flag `ci.yml:7`.
