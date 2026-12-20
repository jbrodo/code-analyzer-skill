---
name: secrets-and-config-check
description: Find hard-coded secrets (API keys, passwords, tokens, private keys, connection strings) and insecure configuration (debug modes, default credentials, disabled TLS checks, permissive CORS, insecure cookies, open cloud resources, privileged containers, risky CI workflows) in code of any language, config files, infrastructure as code and git history, and report each with masked evidence, a CWE, the remediation (rotate, remove, externalise) and a gate verdict. Use when asked to check for leaked or committed secrets, credentials or keys in code, to review configuration, environment files, Dockerfiles, Kubernetes, Terraform or CI pipelines for insecure settings, or before publishing or open-sourcing a repository.
---

# Secrets and configuration check

Find two families of problems and say what to do about each:

| Family | Question it answers | Action it asks for | Catalog |
|---|---|---|---|
| **Secret** (`SC`) | Is a credential that grants access stored where people or machines that should not have it can read it? | Rotate, then remove and externalise | `references/secret-patterns.md` |
| **Insecure configuration** (`IC`) | Does a setting weaken security in an environment that matters (production, a shared cluster, CI)? | Change the setting, enforce it per environment | `references/insecure-config.md` |

Related skills: injection, XSS and other code vulnerabilities belong to **smell-and-security-check**; implementing the remediation (moving a secret to a secret manager, adding a config check) goes to **fix-implementation**; a broad standards scorecard to **best-practices-audit**.

## Workflow

### 1. Fix the scope and the mode
- **Working tree** (default): every tracked file, plus untracked files that are not ignored (`git ls-files --cached --others --exclude-standard`). Also list ignored files that look like secrets (`.env`, `*.pem`, `*.key`, `credentials*`) and say they are not tracked: they are safe in git but may still be shipped (Docker build context, packages).
- **Diff / PR mode**: the added lines of the change. A secret added in one commit and removed in a later one of the same PR is still leaked: check every commit of the PR, not only the final diff.
- **History mode** (when asked, before open-sourcing, or after any real secret is found): all commits and branches. Removing a secret from the latest commit does not remove it from history, forks, clones or CI caches.
- Write the scope, the mode and the gate (step 7) in the report before you start.

### 2. Detect the stack and where configuration lives
- Run `python3 scripts/detect_stack.py <repo-root>`; read the *Security pitfalls* of the guides in `references/languages/` for languages in scope (unknown language: `references/languages/generic.md`).
- List the configuration surfaces: application config (`settings.py`, `application.yml`, `appsettings*.json`, `config/*.rb`, `.env*`), framework profiles per environment, Dockerfiles and compose files, Kubernetes manifests and Helm values, Terraform/CloudFormation/Bicep/Pulumi, CI workflows, web server configs (nginx, Apache), mobile and frontend build configs (anything bundled into a client is public).
- Find out how the project is meant to load secrets (environment variables, a secret manager, sealed secrets, SOPS, Vault): that is the target of every remediation.

### 3. Run the tools that already exist, then the bundled scanner
- Prefer what the project configured: `gitleaks`, `trufflehog`, `detect-secrets` (with its baseline), GitHub secret scanning results; for configuration `checkov`, `tfsec`/`trivy config`, `kube-linter`/`kubescape`, `hadolint`, `zizmor`/`actionlint` for workflows. Never upload code or secrets to an external service, and never run a tool's *verification* mode (it calls the provider with the secret) without asking.
- Run `python3 scripts/scan_secrets.py <path>` (stdlib only, read-only). It reports provider-format keys, private keys, credentials in URLs, secret-named assignments, high-entropy strings and common insecure settings, with values **masked**. Add `--history` to scan every commit (`git log -p --all`), `--json` for raw data, `--include-tests` to include test and example paths. Exit 2 with history_status=incomplete means Git failed or the clone is shallow. Preserve partial findings, disclose the missing history and withhold a clean verdict until the requested scan completes.
- Tool output is a lead, not a verdict: triage every candidate in steps 4 and 5.

### 4. Secrets pass
Use `references/secret-patterns.md`. For each candidate decide:
- **Real secret**: provider format with a plausible value, a private key block, a password or token assigned to a name that means it, a credential in a connection string. Record the provider/system it unlocks and the scope if visible (live vs test key, read vs admin).
- **Not a secret**: a placeholder (`changeme`, `xxx`, `<your-key>`, `${VAR}`), a documented example value, a public identifier (publishable keys, client ids, public keys), a test fixture that cannot reach a real system, a hash or a UUID used as an id. Write the reason in one line, so the next review does not start over.
- **Unsure**: say what would decide it (who owns the key, whether the environment exists) and treat it as real until answered.
Severity from `references/severity-rubric.md`: a real secret that reaches git is `critical` when it grants production or write access, `high` when it is limited (staging, read-only), `medium` for a revoked or expired one that is still in history. Never confirm a secret by using it.

### 5. Insecure configuration pass
Use `references/insecure-config.md`. For each setting establish **which environment it applies to**: a `DEBUG=True` in a dev-only profile is not a finding; the same value as the default that production inherits is. Look for the override before reporting (environment variable, profile, Helm values per environment, Terraform variables). Every item names the file and line, the setting, its effective value in production (or why you could not tell), the CWE and the secure value.

### 6. Remediation
Use `references/remediation.md`. For every real secret the order is fixed: **1. revoke or rotate** (the leaked value is compromised the moment it was pushed), **2. remove** it from the code and load it from the project's secret source, **3. decide on history** (rewriting history is disruptive and does not help forks and clones; it is optional once the secret is rotated), **4. prevent** recurrence (pre-commit hook, CI scan, push protection). For configuration give the secure value and where to enforce it (default secure in the base config, insecure only in an explicit dev profile, a startup check that refuses to run in production with an insecure value).

### 7. Apply the gate
Unless the project defines its own gate, the check **fails** with any real secret in tracked files or in the scanned history that is not yet rotated, or any `critical`/`high` insecure configuration effective in production; it **passes with conditions** with `medium` configuration items, unsure secrets, or rotated secrets still in history; otherwise it **passes**. Report the verdict and the items that drove it.

### 8. Report
Use `references/secrets-report.md` (it extends `references/report-format.md`). Number items `SC1…` for secrets and `IC1…` for configuration. **Never print a secret in full**: show the first 4 characters and the length, e.g. `AKIA…(20)`; this also applies to commit messages, PR comments and logs you write. End with the "Not secrets" list, "Not checked / limits" and at most 5 next steps.

Do not edit files, rewrite history or rotate keys during the check. If the user asks for the remediation, continue with **fix-implementation**; rotation and history rewrites need the owner's explicit go-ahead.

## Rules
- Never echo, log, copy or send a full secret, and never test a credential against its provider without explicit permission.
- A secret removed in a later commit is still leaked. Rotation, not deletion, closes the exposure.
- Anything shipped to a client (frontend bundle, mobile app, public package, Docker image layer) is public, even if it is not in git.
- Placeholders, documented example values and public identifiers are not findings: list them as not secrets with the reason.
- An insecure setting is a finding only where it takes effect: always say which environment and how you know.
- Never invent line numbers, commit hashes, providers or tool output. Quote what you saw, masked.
