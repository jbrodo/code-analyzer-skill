# Secrets and configuration report

Extends `report-format.md`: same Summary, limits and next steps; findings are split into secrets (`SC1…`) and insecure configuration (`IC1…`), each in descending severity.

```markdown
## Summary
<2–4 sentences: what was checked, the gate verdict, the single most urgent action (usually: rotate SC1).>

**Scope:** <working tree / diff <range> / history (<n> commits, <branches>)>   **Mode:** <working tree | diff | history>
**Tools run:** <scan_secrets.py, gitleaks …, or "none (static reading only)">   **Secret source used by the project:** <env vars / Vault / … / none found>

**Gate:** FAIL | PASS WITH CONDITIONS | PASS — <the items that decided it, e.g. "SC1 live AWS key not rotated; IC2 DEBUG on in production">

## Secrets

### SC1 — <type, e.g. AWS access key + secret> · <severity> · <confidence>
- **Where:** `path/to/file.ext:LINE` (also in: `other/file:LINE`; history: first commit `<short sha>` <date>, still present | removed in `<sha>`)
- **Value:** `<first 4 chars>…(<length>)` — never the full value
- **Unlocks:** <system, environment, scope as far as visible; "unknown" if not>
- **Exposure:** <tracked file / history only / Docker layer / client bundle; repository public or private>
- **Remediation:** 1. rotate (owner: <who>) 2. load from <secret source> — minimal diff 3. history: <recommendation> 4. prevention: <hook/CI step>
- **Verify:** <command or check>

## Insecure configuration

### IC1 — <setting> · <severity> · <confidence>
- **Where:** `path/to/config:LINE`
- **Setting:** `<key = value>` (masked if it contains a secret)
- **Effective in:** <production / all environments / dev only> — <evidence: profile, missing override, deploy manifest>
- **Why it matters:** <concrete impact>
- **CWE / OWASP:** CWE-<id> · <A05:2021 / A02:2025>
- **Fix:** <secure value and where to enforce it; minimal diff>
- **Verify:** <linter rule, startup check, test>

## Not secrets (reviewed)
| Location | Value | Reason |
|---|---|---|
| `tests/fixtures/config.py:12` | `test…(12)` | Local test container, `localhost` only |

## Not checked / limits
<History not scanned, production config outside the repo, tools unavailable, binary files skipped.>

## Next steps
<At most 5, ordered: rotations first, then removal, then configuration, then prevention.>
```

## Default gate

Apply the first matching row within the requested scope. Disclose incomplete checks even when another finding already fails the gate.

| Verdict | When |
|---|---|
| **FAIL** | Any real secret (`likely` or `confirmed`) in tracked files, a built artifact or the scanned history that is not yet rotated; any `critical`/`high` configuration item effective in production; in diff mode, any new real secret, including a test credential that reaches a real system. |
| **PASS WITH CONDITIONS** | Incomplete requested scans, including missing history or excluded in-scope files, or `medium` configuration items; unsure secrets waiting for an owner's answer; rotated secrets still in history; settings whose production value is outside the repository (`possible`). List each condition with its owner. |
| **PASS** | Nothing above. Still list the "not secrets" you reviewed. |

## Masking rule
Show the first 4 characters and the total length: `ghp_…(40)`, `RSA private key block…(1679)` (name the key type instead of quoting its header), `postgres://app:****@db.internal:5432/app`. For values shorter than 12 characters show only the length: `…(9)`. Apply it everywhere you write: the report, PR comments, commit messages, issue text and logs.
