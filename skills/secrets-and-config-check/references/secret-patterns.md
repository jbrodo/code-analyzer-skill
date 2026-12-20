# Secret patterns catalog

A **secret** is any value that grants access by being known: API keys, passwords, tokens, private keys, signing secrets, connection strings with credentials, session or cookie secrets, encryption keys. CWE-798 (hard-coded credentials), CWE-259 (hard-coded password), CWE-321 (hard-coded cryptographic key), CWE-312/CWE-532 (cleartext storage / secrets in logs), CWE-540 (sensitive data in source). OWASP Top 10: `A07:2021 / A07:2025` for credentials, `A02:2021 Cryptographic Failures / A04:2025 Cryptographic Failures` for keys.

## Where secrets hide
- Source code: constants, default arguments, test setup that points at real systems, commented-out lines.
- Config: `.env*`, `settings*.py`, `application*.yml|properties`, `appsettings*.json`, `config/*.yml`, `wp-config.php`, `.npmrc`, `.pypirc`, `pip.conf`, `.netrc`, `.dockercfg`, `~/.aws/credentials` copies, `kubeconfig`, Terraform `*.tfvars` and `terraform.tfstate` (state stores secrets in cleartext).
- Infrastructure: Dockerfile `ENV`/`ARG` with values (they stay in image layers and `docker history`), compose `environment:`, Kubernetes `Secret` manifests (base64 is encoding, not encryption), Helm `values.yaml`, CloudFormation parameters with `Default`.
- CI: workflow files with literal tokens, scripts that `echo` secrets, `set -x` around secret use, artifacts and caches.
- Notebooks (`.ipynb` outputs keep printed values), fixtures, SQL dumps, HAR files, logs, screenshots described in docs.
- Client code: frontend bundles, mobile apps (`strings.xml`, `Info.plist`, `google-services.json` is mostly public ids but check), desktop apps. Anything shipped is public.
- Git history, other branches, tags, stashes pushed by mistake, and deleted files.

## High-confidence formats (provider prefixes)
Match these before generic rules. Confirm the length and character set; a prefix alone is not enough.

| Provider / type | Shape | Notes |
|---|---|---|
| AWS access key id | `AKIA` or `ASIA` + 16 upper-case alphanumerics | The id alone is not a secret, but it is almost always next to the secret key (40 chars, base64-like). `AKIAIOSFODNN7EXAMPLE` is the documented example. |
| GitHub tokens | `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_` + 36 alphanumerics; `github_pat_` + 82 chars | Fine-grained and classic PATs, OAuth, app tokens. |
| GitLab tokens | `glpat-` + 20 chars | Also `gldt-`, `glrt-` for deploy/runner tokens. |
| Slack | `xoxb-`, `xoxp-`, `xoxa-`, `xoxs-`; webhooks `hooks.slack.com/services/T…/B…/…` | Webhook URLs are secrets. |
| Stripe | `sk_live_`, `rk_live_` (secret, restricted); `sk_test_` | `pk_live_`/`pk_test_` are publishable: not secrets. `sk_test_` is `high`, not `critical`, unless test mode exposes real data. |
| Google | `AIza` + 35 chars (API key); service-account JSON with `"private_key"` | Browser API keys are often meant to be public but must be restricted by referrer/API: check, do not assume. |
| Azure | storage `AccountKey=` (88 chars base64) in connection strings; `SharedAccessSignature`/`sig=` in SAS URLs; client secrets | |
| OpenAI / Anthropic / other LLM APIs | `sk-` + long string, `sk-proj-`, `sk-ant-` | |
| Twilio, SendGrid, Mailgun | `SK` + 32 hex, `SG.` + two base64 parts, `key-` + 32 hex | |
| npm, PyPI, RubyGems | `npm_` + 36, `pypi-` + long base64, `rubygems_` + 48 hex | Publish tokens: supply-chain risk, treat as `critical`. |
| JWT | three base64url parts starting `eyJ` | A signed token may be expired; a **signing secret** next to it is the real problem. |
| Private keys | `-----BEGIN (RSA \|EC \|DSA \|OPENSSH \|PGP \|ENCRYPTED )?PRIVATE KEY-----` | `ENCRYPTED` keys still need their passphrase protected; report as `high`. Public keys and certificates are not secrets. |
| Credentials in URLs | `scheme://user:password@host` (postgres, mysql, mongodb, redis, amqp, https) | Password `@` encoded as `%40`. |

## Generic rules (lower confidence, need triage)
- **Secret-named assignment**: a name containing `password`, `passwd`, `pwd`, `secret`, `token`, `api_key`, `apikey`, `access_key`, `private_key`, `client_secret`, `auth`, `credential`, `signing_key`, `encryption_key` assigned a literal string of 8+ characters that is not a placeholder. Works across languages: `=`, `:`, `=>`, `:=`, XML attributes and elements, YAML and properties keys.
- **High entropy**: a literal of 20+ characters with Shannon entropy above ~4.0 (base64 alphabet) or ~3.0 (hex) bits per character, close to a secret-like name or in a config file. Hashes, UUIDs, integrity hashes (`sha512-…` in lock files), and binary data are common false positives.
- **Basic auth headers**: `Authorization: Basic <base64>` and `Bearer <token>` with literal values.
- **Framework secrets**: Django `SECRET_KEY`, Flask `SECRET_KEY` / `app.secret_key`, Rails `secret_key_base` and `master.key`, Laravel `APP_KEY`, Spring `jwt.secret`, ASP.NET `MachineKey`. A leaked framework secret lets an attacker forge sessions or, in some frameworks, reach code execution through signed serialized data: `critical`.

## Not secrets (write the reason and move on)
- Placeholders: `changeme`, `password`, `secret`, `xxx…`, `***`, `<your-token>`, `your_api_key_here`, `TODO`, `dummy`, `example`, empty strings.
- References: `${VAR}`, `$VAR`, `%VAR%`, `{{ .Values.x }}`, `os.environ["X"]`, `process.env.X`, `ENV.fetch("X")`, `@Value("${x}")`, `secretKeyRef`, `!Ref`, `data.aws_secretsmanager_secret_version`.
- Documented example values from provider docs (e.g. the AWS example key above).
- Public identifiers: publishable keys, OAuth client ids, Firebase web config, public keys, certificates, SSH `known_hosts`.
- Test fixtures that cannot reach a real system: local containers, fake servers, generated keys used only in tests. Say how you know (for example the host is `localhost` or a test container).
- Hashes of passwords stored on purpose (bcrypt `$2b$…`, argon2 `$argon2id$…`) are not plaintext secrets, but a fixture user with a known password in production seed data is.

## Triage questions
1. What does it unlock (provider, account, environment), and with which scope?
2. Is it live? Look for signs, never test it: `live` vs `test` prefixes, production hostnames, a matching entry in deployment config, recent commits that use it.
3. Where has it been exposed: which files, which commits (`git log -S '<first 8 chars>' --all --oneline`), which branches, was the repository ever public, was it in a built artifact or image?
4. Who owns it and can rotate it?
