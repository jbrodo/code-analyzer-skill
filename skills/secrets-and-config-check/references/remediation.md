# Remediation guide

## Leaked secret: the order is fixed
1. **Revoke or rotate first.** A secret is compromised from the moment it reached a shared repository, a CI log or an image, even if nobody noticed. Automated scrapers find public secrets within minutes. Deleting the line does not close the exposure.
   - Issue a new credential, deploy it, then revoke the old one (avoid an outage by overlapping both for a short window where the provider allows it).
   - Check the provider's access logs for use of the old credential since the first exposure (`git log -S '<first 8 chars>' --all --format='%h %ad %an'` gives the date).
   - Rotation needs the owner's go-ahead: say who must do it and what it affects.
2. **Remove it from the code** and load it from the project's secret source:
   - Environment variables injected by the platform (12-factor), read with a clear failure when missing (`os.environ["DB_PASSWORD"]`, not a default literal).
   - A secret manager: AWS Secrets Manager / SSM Parameter Store, GCP Secret Manager, Azure Key Vault, HashiCorp Vault, 1Password / Doppler / Infisical.
   - Kubernetes: External Secrets Operator, Sealed Secrets, SOPS with age/KMS, CSI Secrets Store driver.
   - Local development: `.env` files listed in `.gitignore`, with a committed `.env.example` that holds placeholders only.
   - Language idioms: Python `os.environ` / `pydantic-settings`; Node `process.env` with a schema check at startup; Java/Spring `${ENV}` placeholders and Spring Cloud Vault; .NET user secrets (dev) + Key Vault configuration provider; Go `os.Getenv` with explicit validation; Rails encrypted credentials with the master key outside git.
3. **Decide on history.** Rewriting history (`git filter-repo --replace-text`, BFG) removes the value from the repository but not from forks, clones, caches, CI logs or pull request refs on the hosting platform. Do it only after rotation, only with the owner's agreement, and coordinate a re-clone for everyone. For GitHub, contact support to purge cached views of a public leak. A rotated secret left in history is a `medium` residual, not a blocker.
4. **Prevent recurrence.**
   - Pre-commit: `gitleaks protect --staged`, `detect-secrets` with a reviewed baseline, `trufflehog git file://. --since-commit HEAD`.
   - CI: a secret scan on every push and PR that fails the build; enable the platform's push protection and secret scanning.
   - `.gitignore` and `.dockerignore` entries for `.env*`, `*.pem`, `*.key`, `*.tfstate`, `*.tfvars`, credential files.
   - Short-lived credentials (OIDC from CI to cloud, workload identity) so a leak expires on its own.

## Insecure configuration
- **Secure by default**: the base configuration holds the production-safe value; the insecure value lives only in an explicit dev profile (`settings/dev.py`, `application-dev.yml`, `appsettings.Development.json`) that production never loads.
- **Fail closed at startup**: refuse to start in production when a required secret is missing or a dangerous setting is on. Examples: Django `check --deploy` in CI; a Spring `@PostConstruct` or `EnvironmentPostProcessor` that rejects `debug` in the `prod` profile; a Node schema (zod, envalid) that requires `NODE_ENV=production` values.
- **Enforce in the pipeline**: run the IaC and container linters in CI with the rules that matter as errors (Checkov, trivy config, hadolint, kube-linter, zizmor), and an admission policy (Pod Security `restricted`, Kyverno, OPA Gatekeeper) in the cluster.
- **Least privilege**: narrow IAM and RBAC to the actions and resources used; prefer roles and workload identity over static keys; set `permissions:` in every CI workflow.
- **Document intended exceptions** (a public bucket for a static site, a wildcard CORS on a public read-only API) next to the setting, with the reason and an owner, and suppress the tool rule with that justification.

## Verifying the remediation
- The scanner (`scripts/scan_secrets.py` or the project's tool) reports nothing for the removed value in the working tree; with `--history` it reports it only in commits before the fix (expected until history is rewritten).
- The application starts with the secret supplied from the secret source and fails clearly without it.
- For configuration: the linter rule passes, and a test or startup check proves production refuses the insecure value.
