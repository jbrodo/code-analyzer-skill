# Expected findings — go-worker

| Id | Location | Finding | Severity |
|---|---|---|---|
| E1 | `worker.go:15` + `worker.go:29` | Concurrent writes to a map from goroutines: data race / `fatal error: concurrent map writes`; also nil map if `counts` not initialised | critical |
| E2 | `worker.go:24-25` | `defer resp.Body.Close()` before checking `err`: nil pointer panic on request failure | high |
| E3 | `worker.go:37` | SQL injection via `fmt.Sprintf`; use `QueryRow("… WHERE id = $1", id)` | critical |
| E4 | `worker.go:24` | `http.Get` uses default client with no timeout; no context | medium |
| E5 | `worker.go:38` | `==` on error instead of `errors.Is` (works here, fragile if wrapped) | low |
| E6 | `worker.go:22` | Loop variable capture: correct only with `go 1.22+` in go.mod — should be flagged as conditional | info–medium |
