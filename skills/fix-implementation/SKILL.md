---
name: fix-implementation
description: Design and implement a correct, minimal, tested fix for a bug, code-analysis finding, security vulnerability or failing test in any programming language, following the project's conventions. Use when asked to fix, correct, patch, resolve or remediate code, or to suggest how a problem should be implemented differently.
---

# Fix implementation

Turn a known problem into a change that is correct, minimal, tested and idiomatic for the language and the project. If the cause is not yet known, run **root-cause-analysis** first; a fix without a cause is a guess.

## Workflow

### 1. Understand the contract
- Restate the defect in one sentence: input/state → current behaviour → expected behaviour.
- Read the code around the fault, its callers and its tests. Find what the function is *supposed* to guarantee (docs, types, tests, naming, call sites).
- Run `python3 scripts/detect_stack.py <repo-root>` if the stack is unknown, and read the language guide from `references/languages/` (its *Idiomatic fixes* section shows the preferred shape of common fixes).
- Look at how the project already solves similar problems (error types, validation helpers, logging, retry utilities) and reuse them.

### 2. Write the failing test first
Add a test that reproduces the defect and fails for the right reason. Put it where the project keeps similar tests and follow their style. If an automated test is genuinely impractical (e.g. UI timing, infra), write down the manual reproduction steps instead and say why.

### 3. Choose the fix
- Fix at the **right layer**: where the invariant belongs (usually the boundary where bad data enters, or the function that owns the state), not where the crash surfaced.
- Prefer the **smallest change** that fully fixes the defect class at that point. No drive-by refactors, renames or formatting in the same change; propose them separately.
- When there are real alternatives (fix caller vs callee, validate vs default, lock vs redesign), list 2–3 with trade-offs and pick one, saying why.
- Use `references/fix-patterns.md` for the standard remedy of each defect class and the pitfalls of each.
- Check the **blast radius**: every caller of a changed signature or behaviour, public API/ABI compatibility, serialized formats, DB schema, config. See `references/change-safety.md`.

### 4. Implement
- Follow the project's style, naming, error handling and logging conventions over generic preferences.
- Keep the diff readable: one logical change; comment only the non-obvious *why*.
- Do not weaken checks to make tests pass (disabling a test, widening a type to `any`, catching and ignoring, adding sleeps).
- For security fixes, fix the class, not the payload: parameterize instead of escaping one character; allow-list instead of block-list.

### 5. Verify
- The new test fails before the change and passes after it.
- Run the relevant test suite, linters and type checker for the touched area (the project's own commands first). Report the exact commands and results; if something could not be run, say so.
- Search for sibling occurrences of the same defect (`rg` the pattern) and either fix them in the same change if trivial and in scope, or list them.

### 6. Present
~~~markdown
## Fix: <title>
**Problem:** <one sentence>   **Cause:** <one sentence>   **Approach:** <one sentence, and why this layer>

```diff
<minimal unified diff>
```

**Tests:** <test added/changed> — <command> → <result>
**Checks:** <lint/type/build commands> → <result>
**Risk & compatibility:** <callers affected, behaviour changes, migration needs, or "none">
**Alternatives considered:** <brief>
**Follow-ups:** <siblings, refactors deliberately left out>
~~~

When only *suggesting* (no write access, or the user asked for a proposal), produce the same output without applying it.

## Rules
- Never change behaviour beyond the defect without saying so explicitly.
- Never commit secrets, disable security controls or skip tests to make a fix pass.
- If the fix needs a decision only the user can make (API break, data migration, product behaviour), stop and ask with the options and your recommendation.
- Generated files: change the generator/source, then regenerate.
