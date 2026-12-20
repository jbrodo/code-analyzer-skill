# Expected findings — typescript-upload

| Id | Location | Finding | Severity |
|---|---|---|---|
| E1 | `upload.ts:9` | Command injection and path traversal via `exec` with interpolated `file`; use `execFile` with args and validate the name | critical |
| E2 | `upload.ts:17` | Reflected XSS: `req.query.name` interpolated into HTML | high |
| E3 | `upload.ts:10-12` | Response sent before `exec` finishes; error branch sends a second response (`ERR_HTTP_HEADERS_SENT`) | high |
| E4 | `upload.ts:21-22` | `forEach(async …)` does not await; "all saved" logged before saves finish, rejections unhandled | high |
| E5 | `upload.ts:16` | `|| 10` turns an explicit `0` into 10 (minor; `??` after NaN check) | low |
