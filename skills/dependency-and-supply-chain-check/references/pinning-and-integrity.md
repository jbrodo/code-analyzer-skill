# Pinning, lock files and integrity

A **pinning and integrity** item says: the same commit can build with different third-party code tomorrow, or with code whose integrity nobody checks. CWE-494 (download of code without integrity check), CWE-829, CWE-1357 · OWASP **A08:2021** Software and Data Integrity Failures / **A03:2025** Software Supply Chain Failures.

## Policy: applications vs libraries

- **Application** (deployed service, CLI shipped as binary, container image): exact versions of everything through a **committed lock file**, installed in CI in frozen mode. Ranges in the manifest are fine *if* the lock file is committed and used.
- **Library** (published package): declare compatible **ranges** in the manifest so consumers can deduplicate; do not pin exact versions of dependencies. A lock file is still useful for its own CI and tests. Do not report ranges in a library manifest.
- Monorepos and workspaces usually keep one lock file at the root: look for it before reporting it missing.

## Per ecosystem

| Ecosystem | Lock file | Frozen install in CI | Integrity | Floating specs to flag |
|---|---|---|---|---|
| npm | `package-lock.json` / `npm-shrinkwrap.json` | `npm ci` | `integrity` (SHA-512) per package | `*`, `latest`, `x`, `>=`, git/URL deps without a commit SHA |
| Yarn | `yarn.lock` | `yarn install --immutable` (Berry) / `--frozen-lockfile` (v1) | checksum / `integrity` | as npm |
| pnpm | `pnpm-lock.yaml` | `pnpm install --frozen-lockfile` | `integrity` | as npm |
| Python | `poetry.lock`, `uv.lock`, `pdm.lock`, `Pipfile.lock`, or `requirements.txt` compiled with hashes | `pip install --require-hashes -r …` · `uv sync --locked` · `poetry install --sync` (with lock check) · `pipenv install --deploy` | `--hash=sha256:` / hashes in the lock | no version, `>=` without upper bound, `-e git+…@branch`, `--extra-index-url` |
| Go | `go.sum` | `go mod download && go mod verify`; `GOFLAGS=-mod=readonly` | `go.sum` + checksum database (`GONOSUMDB`/`GONOSUMCHECK`/`GOFLAGS=-insecure` weaken it) | `replace` to forks or local paths |
| Rust | `Cargo.lock` (commit it for binaries; optional for libraries) | `cargo build --locked` | checksums in `Cargo.lock` | `"*"`, git deps without `rev` |
| Ruby | `Gemfile.lock` | `bundle config set frozen true` / `BUNDLE_FROZEN=true` | `CHECKSUMS` section (Bundler 2.6+) | no version, git deps without `ref`, several global `source`s |
| PHP | `composer.lock` | `composer install` (never `update` in CI) | `dist.shasum` (often empty: rely on HTTPS + lock) | `*`, `dev-…` branches, `secure-http: false` |
| Maven | none built in (versions are exact unless ranges) | `mvn -B` with versions fixed; `maven-enforcer-plugin` `requireReleaseDeps`, `banDynamicVersions` | checksum policy `fail` on repositories | `LATEST`, `RELEASE`, `[1.0,)`, `-SNAPSHOT` |
| Gradle | `gradle.lockfile` (dependency locking) | `--write-locks` once, then locked builds | `gradle/verification-metadata.xml` (dependency verification) | `+`, `latest.release`, `-SNAPSHOT`; check `gradle-wrapper.properties` has `distributionSha256Sum` |
| .NET | `packages.lock.json` (`RestorePackagesWithLockFile`) | `dotnet restore --locked-mode` | content hash in the lock; signed packages | `*` / ranges; several sources without `packageSourceMapping` |

## Build and delivery pipeline

| Item | Finding | Fix | Default severity |
|---|---|---|---|
| GitHub Action by tag or branch (`uses: org/action@v3`, `@main`) | the tag can be moved to new code that runs with the job's secrets and token | pin to the full commit SHA with the tag as a comment (`@<40-hex> # v3.1.0`); let Dependabot/Renovate update it | medium for third-party actions (high if the job has deploy secrets or `contents: write`); low for `actions/*` and `github/*` |
| `pull_request_target` or `workflow_run` that checks out and runs PR code | untrusted code with secrets ("pwn request") | run untrusted code in `pull_request`; keep `pull_request_target` to labelling/commenting without checkout | high |
| Workflow token permissions | no `permissions:` block (defaults may be write-all) | `permissions: contents: read` at the top, widen per job | low–medium |
| Base image without digest (`FROM node:20`, `FROM python`) | the tag points to a new image on every pull | `FROM node:20.11-alpine@sha256:…`, updated by Renovate/Dependabot | low with a specific tag, medium with no tag or `latest` |
| `curl … \| sh`, `iwr … \| iex`, `ADD https://…` | remote code runs without a checksum or signature | download, verify a pinned SHA-256 (or a signature), then run; or use a package manager | medium (high in release / deploy jobs) |
| Registry over `http://`, `strict-ssl=false`, `--trusted-host`, `secure-http: false` | packages can be swapped in transit | HTTPS only | high |
| Registry token committed (`.npmrc` `_authToken=…`, `pip.conf` with password) | credential exposure, and anyone can publish as you | remove, rotate, use CI secrets / env vars | critical |
| No automated updates | fixes arrive late or never | Dependabot or Renovate, with grouping and auto-merge only for patch updates that pass tests | info–low |
| No SBOM / provenance for released artifacts (when asked about supply-chain maturity) | consumers cannot verify what is inside | SBOM (CycloneDX / SPDX via `syft`, `cdxgen`), provenance (npm `--provenance`, Sigstore / SLSA build provenance, PyPI trusted publishing) | info |

Report a group of identical findings (for example 14 actions pinned by tag) as one item with a count and the list of lines.
