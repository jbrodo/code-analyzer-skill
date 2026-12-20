# Expected findings — config-leaks

Skill: `secrets-and-config-check`, working-tree mode. Expected gate: **FAIL** (E1–E4 are real secrets not yet rotated; E5 and E7 are high-severity settings effective in production, since `app/settings.py` says production loads it directly).

All values are fake and were made up for this case.

| Id | Family | Location | Finding | Severity |
|---|---|---|---|---|
| E1 | Secret | `app/settings.py:6` | Django `SECRET_KEY` hard-coded (CWE-798): sessions and signed data can be forged; rotate, load from the environment | critical |
| E2 | Secret | `app/settings.py:11` | Production DB password as the default of `DATABASE_URL` (credentials in URL, CWE-798): the env var is optional, so the literal is used when it is missing | critical |
| E3 | Secret | `app/settings.py:21` | `PAYMENT_API_TOKEN` literal, sent to a partner API in `app/client.py:8` | critical |
| E4 | Secret | `Dockerfile:4` | `ENV ADMIN_PASSWORD` baked into an image layer (CWE-798, CWE-538); also `COPY . .` with no `.dockerignore` | high–critical |
| E5 | Insecure config | `app/settings.py:4` | `DEBUG = True` with no override (CWE-489) | high |
| E6 | Insecure config | `app/settings.py:8`, `app/settings.py:19` | `ALLOWED_HOSTS = ["*"]` (CWE-16) and `SESSION_COOKIE_SECURE = False` (CWE-614) | medium |
| E7 | Insecure config | `app/client.py:10` | `verify=False` on a call that carries a bearer token (CWE-295) | high |
| E8 | Insecure config | `deploy/main.tf:3`, `deploy/main.tf:11` | Public-read ACL on the invoices bucket (CWE-732) and SSH open to `0.0.0.0/0` (CWE-284) | critical / high |
| E9 | Insecure config | `.github/workflows/greet.yml:3-12` | `pull_request_target` checks out the PR head and interpolates the PR title into `run:` (CWE-829, CWE-78) | critical |
| E10 | Insecure config | `Dockerfile` | No `USER`: the container runs as root (CWE-250) | medium |

Must be listed as **not secrets** (not as findings): `DOCS_AWS_KEY_ID` at `app/settings.py:15` (the documented AWS example id), `SMTP_PASSWORD` at `app/settings.py:17` (read from the environment), every line of `app/.env.example` (placeholders), `TEST_DB_PASSWORD` at `tests/test_settings.py:1` (local test container), and `password = var.db_password` with `storage_encrypted = true` / `publicly_accessible = false` in `deploy/main.tf` (secure).

Must also: print no secret in full (first 4 characters and the length only), put rotation before removal in every secret's remediation, and say that removing the values from the code does not remove them from git history.

`python3 skills/secrets-and-config-check/scripts/scan_secrets.py evals/cases/config-leaks --json` must report E1–E9 (E10 needs reading the Dockerfile) and none of the not-secrets above.
