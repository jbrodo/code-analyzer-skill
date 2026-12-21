# Insecure configuration catalog

An **insecure configuration** is a setting that weakens a security control where it takes effect. The same value can be fine in a dev profile and `critical` in production, so every item must state the **effective environment** and the evidence for it (profile name, the override that is missing, the deploy manifest that loads the file).

OWASP Top 10: Security Misconfiguration is `A05:2021 / A02:2025`. Use a more specific category when it fits (for example `A02:2021 / A04:2025` Cryptographic Failures for disabled TLS checks, `A07` for default credentials, `A08:2021 / A03:2025 Software Supply Chain Failures` for unpinned CI actions and dependencies).

## Tools (use what is installed or configured)
Checkov, tfsec / `trivy config`, KICS (IaC); kube-linter, kubescape, Polaris (Kubernetes); hadolint, `trivy image`, Dockle (containers); zizmor, actionlint (GitHub Actions); framework checks such as `python manage.py check --deploy` (Django), Spring Boot actuator config review, `brakeman` (Rails config). Results are leads: confirm the effective environment.

## Application and framework

| Setting | CWE | Insecure when | Secure value | Default severity (production) |
|---|---|---|---|---|
| Debug / development mode (`DEBUG=True`, `app.debug`, `ASPNETCORE_ENVIRONMENT=Development`, `config.consider_all_requests_local`, `APP_DEBUG=true`, Werkzeug debugger) | 489, 215 | Effective in production: verbose errors, debug consoles that run code | Off by default; on only in an explicit dev profile | critical (interactive debugger), high (verbose errors) |
| Framework secret is a literal, default or empty (`SECRET_KEY`, `secret_key_base`, `APP_KEY`, JWT signing secret) | 798, 321 | Always (see secret catalog) | Loaded from the secret source, long and random | critical |
| Allowed hosts / trusted proxies wildcard (`ALLOWED_HOSTS = ['*']`, trust all `X-Forwarded-*`) | 16, 348 | Production behind no strict proxy | Explicit host list; trust only the known proxy | medium |
| Admin, actuator, metrics, debug endpoints exposed (`management.endpoints.web.exposure.include=*`, `/actuator/env`, `/heapdump`, Django admin on default path without extra protection, `phpinfo()`) | 200, 215 | Reachable without auth from untrusted networks | Only `health`/`info`; others on an internal port with auth | high (env, heapdump: critical) |
| CORS allows any origin with credentials, or reflects `Origin` | 942 | Endpoints return private data | Explicit origin allow-list | high |
| Session cookies without `Secure`, `HttpOnly`, `SameSite` (`SESSION_COOKIE_SECURE=False`) | 614, 1004, 1275 | Cookie authenticates a user | All three set (`SameSite=Lax` or `Strict`) | medium |
| CSRF protection disabled globally | 352 | Cookie-authenticated state-changing endpoints | Enabled; exempt only token-authenticated APIs | high |
| Security headers missing or disabled (HSTS, CSP, `X-Content-Type-Options`, `frame-ancestors`) | 693, 1021 | Browser-facing app | Set by framework middleware or the proxy | low–medium |
| Default or sample credentials (`admin/admin`, seed users, default DB passwords, `guest` on RabbitMQ) | 1392, 1393 | Deployed or reachable | Generated at deploy time, forced change | critical |
| Weak password or token policy in config (short JWT expiry disabled, `none` algorithm allowed, bcrypt cost < 10) | 521, 347, 916 | Auth paths | Library defaults or stronger | high |
| Verbose logging of requests, headers or bodies (`log_level=DEBUG` with request dumps, SQL logging with parameters) | 532 | Production with secrets or PII in traffic | INFO; redaction of auth headers and fields | medium |
| Mass assignment / binding everything (`params.permit!`, `$guarded = []`, binding entities directly) | 915 | User-facing forms or APIs | Explicit allow-list or DTOs | high |

## Transport and crypto settings

| Setting | CWE | Insecure when | Secure value | Default severity |
|---|---|---|---|---|
| TLS certificate verification disabled (`verify=False`, `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `InsecureSkipVerify: true`, trust-all `TrustManager`, `ServerCertificateValidationCallback => true`, `curl -k`) | 295 | Any network you do not control | Verification on; pin a private CA if needed | high |
| Plain HTTP or unencrypted protocols for sensitive data (`http://` APIs, `sslmode=disable`, `ws://`, SMTP without TLS) | 319 | Crosses an untrusted network | TLS (`sslmode=verify-full`) | high |
| Old protocols and ciphers (SSLv3, TLS 1.0/1.1, RC4, 3DES, export ciphers) | 326, 327 | Public endpoints | TLS 1.2+ with modern suites | medium |
| HTTPS redirect / HSTS disabled on public apps | 319 | Browser-facing | Redirect + HSTS | medium |

## Containers (Dockerfile, compose)

| Setting | CWE | Insecure when | Secure value | Default severity |
|---|---|---|---|---|
| Secret in `ENV`, `ARG` or `COPY`ed file (`.env`, keys) | 798, 538 | Always: layers keep it | Build secrets (`RUN --mount=type=secret`), runtime injection, `.dockerignore` | critical |
| Runs as root (explicit or inherited, check runtime overrides), `privileged: true`, extra capabilities, `docker.sock` mounted | 250, 269 | Production or shared hosts | Non-root `USER`, drop capabilities, no socket mount | high (socket, privileged: critical) |
| Unpinned base image (`:latest`) or `curl … \| sh` during build | 494, 1357 | Release images | Pin by digest; verify downloads | medium |
| Ports bound to `0.0.0.0` for internal services (DB, Redis, admin) in compose used beyond a laptop | 668 | Hosts on shared networks | Bind to `127.0.0.1` or an internal network | medium |
| No `.dockerignore`, so `.git`, `.env`, keys enter the build context | 538 | Images pushed to a registry | `.dockerignore` that excludes them | high if secrets are present |

## Kubernetes and Helm

| Setting | CWE | Insecure when | Secure value | Default severity |
|---|---|---|---|---|
| Secrets in plain `Secret` manifests or `values.yaml` committed to git | 312, 798 | Real values | Sealed Secrets, SOPS, External Secrets, CSI driver | critical |
| `privileged: true`, `allowPrivilegeEscalation: true`, `runAsUser: 0`, `hostPath`, `hostNetwork`, `hostPID` | 250, 269 | Production clusters | `runAsNonRoot`, `readOnlyRootFilesystem`, drop `ALL` capabilities, Pod Security `restricted` | high |
| RBAC wildcards (`verbs: ["*"]`, `resources: ["*"]`), `cluster-admin` bound to service accounts | 269, 732 | Any workload | Least-privilege roles | high |
| Service type `LoadBalancer`/`NodePort` for internal components; no `NetworkPolicy` | 668 | Internet-facing clusters | `ClusterIP` + ingress with auth; default-deny policies | medium |
| No resource limits | 400, 770 | Shared clusters | Requests and limits | low–medium |

## Cloud and infrastructure as code (Terraform, CloudFormation, Bicep, Pulumi)

| Setting | CWE | Insecure when | Secure value | Default severity |
|---|---|---|---|---|
| Public storage (`acl = "public-read"`, block public access off, `allow_blob_public_access = true`) | 284, 732 | Bucket holds non-public data | Private; public only by documented intent | critical |
| Security group / firewall open to `0.0.0.0/0` or `::/0` on admin and data ports (22, 3389, 3306, 5432, 6379, 9200, 27017) | 284 | Always for these ports | Restricted CIDRs, bastion, SSM / IAP | high |
| IAM wildcards (`"Action": "*"`, `"Resource": "*"`, `iam:PassRole` on `*`), long-lived access keys for users | 269, 732 | Any role used by workloads or CI | Least privilege; OIDC federation for CI | high |
| Encryption at rest disabled (`storage_encrypted = false`, unencrypted EBS, SSE off) | 311 | Data with PII or secrets | Encryption with managed keys | medium |
| Logging and audit off (CloudTrail, flow logs, access logs) | 778 | Production accounts | On, with retention | medium |
| Databases publicly accessible (`publicly_accessible = true`) | 668 | Always unless documented | Private subnets | high |
| `terraform.tfstate` or `*.tfvars` with real values committed; remote state without encryption or locking | 312 | Always | Remote encrypted backend, values from a secret source | critical |

## CI/CD (GitHub Actions and similar)

| Setting | CWE | Insecure when | Secure value | Default severity |
|---|---|---|---|---|
| `pull_request_target` or `workflow_run` that checks out and runs code from the PR head | 829, 94 | Public repositories or forks allowed | Use `pull_request`; never run untrusted code with secrets | critical |
| Untrusted input interpolated into `run:` (`${{ github.event.issue.title }}`, `head_ref`, PR body) | 78 | Any event a stranger can trigger | Pass through `env:` and quote | high |
| Default broad `GITHUB_TOKEN` permissions (no `permissions:` block, `write-all`) | 250 | Any workflow | `permissions: contents: read` at top, widen per job | medium |
| Third-party actions pinned by tag or branch | 1357, 494 | Jobs with secrets or write tokens | Pin by full commit SHA | medium |
| Secrets printed (`echo $TOKEN`, `set -x`, `env` dumps, uploaded as artifacts) | 532 | Any | Mask, avoid printing, scope secrets to the job that needs them | high |
| Long-lived cloud keys stored as CI secrets | 798 | Cloud deploys | OIDC federation with short-lived credentials | medium |
| Self-hosted runners on public repositories | 829 | Public repositories | GitHub-hosted or ephemeral, isolated runners | high |

## Web servers and proxies
- Directory listing on (`autoindex on`, `Options +Indexes`): CWE-548, medium.
- Serving dotfiles and backups (`.git/`, `.env`, `*.bak`, `*.swp`): CWE-538, high (`.git` or `.env` exposed: critical).
- `server_tokens on` / version banners: low, info unless paired with known vulnerable versions.
- Missing request size or timeout limits on public endpoints: CWE-400, low–medium.

## How to decide the effective environment
1. Find the loading order: base config → profile/environment file → environment variables → secret manager → command-line flags.
2. Check what production sets: deploy manifests, Helm values per environment, Terraform workspaces, platform settings documented in the repository.
3. If production values live outside the repository, the item is `possible` confidence: state the exact question ("is `DJANGO_DEBUG` set to `False` in the production environment?") and who can answer it.
4. A secure default with an insecure dev override is good practice, not a finding. An insecure default that production must remember to override is a finding (`medium` at least), because one missing variable makes it real.
