---
name: pr-review
description: Review a pull request, merge request or branch for introduced risks. Use for general PR reviews, merge decisions and line-anchored review comments. For a single requested check such as coverage, use that specialist directly.
---

# PR review

Review **what the pull request changes** and tell the author and the reviewer what could go wrong after merge. The unit of work is the diff: every comment points to a changed line or to code the change breaks. Give a merge verdict, not a general audit.

Related skills: a whole-repository or module review is **code-analysis**; a SonarQube-style quality or security gate is **smell-and-security-check**; applying the requested changes is **fix-implementation**; a regression already seen in production is **root-cause-analysis**.

For a merge decision, keep one review verdict. Use specialist evidence where relevant and explain whether it changes the merge risk. A request limited to a specialist check needs only that check.

## Workflow

### 1. Get the diff and its intent
- Get the change against its **merge base**, never against the tip of the target branch (that would show other people's commits as removed):
  - GitHub: `gh pr diff <n>` and `gh pr view <n> --json title,body,baseRefName,headRefName,files,commits` (REST only: `gh api repos/<owner>/<repo>/pulls/<n>` with `Accept: application/vnd.github.diff`).
  - GitLab: `glab mr diff <n>`. Local branch: `git fetch origin <base>` then `git diff --merge-base origin/<base>` (or `git diff origin/<base>...HEAD`).
  - A pasted diff or patch file is fine: say that you could not see the rest of the repository if so.
- Read the PR title, description, linked issue and commit messages. Write down the **stated intent** in one sentence. A change that does more or less than its intent is itself a finding.
- If the diff is empty, generated only, or cannot be obtained, stop and say so.

### 2. Map the risk areas
Run `python3 scripts/diff_risk.py <file.diff | ->` (or `--base origin/<base>` inside the repository; stdlib only, read-only). It lists the files riskiest first with tags (migration, dependency, CI, auth, money/PII, public API, SQL built from strings, broad catch, debug leftovers…) and change-level signals (source without tests, deleted tests, lockfile without manifest, migration shipped with code, very large diff). Use it to decide the reading order; it is a map, not a verdict.

Then run `python3 scripts/detect_stack.py <repo-root>` when you have the repository, and read only the guides in `references/languages/` for the languages the diff touches (sections *High-signal bug patterns* and *Security pitfalls*). Unknown language: `references/languages/generic.md`.

### 3. Read each hunk in context
For every changed file, riskiest first:
- Read the whole function or block around each hunk, not just the `+` lines. A removed guard, a changed default, or a moved line matters as much as added code.
- For every changed signature, constant, config key, route, message or column: **find the callers and consumers outside the diff** (`git grep -n <name>`, the IDE index, other services' clients). A change that compiles in the diff can break code the diff does not show.
- Compare old and new behaviour on concrete inputs: what returns, raises, writes or sends differently now?
- Skip generated, vendored and lockfile content except to check what versions changed.

### 4. Check the merge risks
Go through `references/risk-checklist.md` for the areas the diff touches. The categories are: behaviour change and intent · contracts and compatibility (API, schema, events, config, CLI, files) · data and migrations · security · concurrency and async · error handling and resilience · performance at scale · dependencies and supply chain · tests · deploy, rollout and rollback · observability · scope and hygiene. Every category is a question with what evidence answers it.
- Resolve every tag that `diff_risk.py` printed for a changed file: it becomes a finding, or one line under *Not checked / limits* says why it is not one. A tag never disappears unanswered.
- Debug output added by the diff (`print`, `console.log`, `println`, `var_dump`, `debugger`, `breakpoint()`, a logger at debug level left in a handler) is always a comment: `low`, or `medium` and up when it writes personal data, tokens or secrets to stdout or logs. Group several into one finding that lists every line.

### 5. Run what is cheap
If you have the repository: run the project's tests for the touched modules, the type checker and the linter on the changed files (commands from `detect_stack.py`, the CI workflow or package scripts). For local checks use a unique temporary worktree at the PR head (`git worktree add --detach <fresh-path> <head-sha>`). On exit remove only the clean worktree created for this review with `git worktree remove <fresh-path>`. If cleanup fails, report the path and preserve changes. Never run migrations against a real database, deploy, or call production services. Say exactly what you ran; if nothing, write "static reading only".

### 6. Validate every finding
- Look for the guard before reporting: a caller's validation, a framework default, a feature flag that keeps the path off, a test that already covers the case, a later commit in the same PR.
- State the trigger: "after merge, input X at `file:line` gives Y instead of Z".
- Severity and confidence from `references/severity-rubric.md`. A `high`+ finding with `possible` confidence says what the author must check.
- Keep **introduced** risks apart from **pre-existing** ones the diff only touches; report pre-existing ones only if `high`+ and in a separate list. Pre-existing problems never block the merge.

### 7. Give the verdict and write the review
Use `references/review-report.md` (it extends `references/report-format.md`). Apply the first matching verdict to introduced risks only.
- **BLOCK**: any `critical` or `high` introduced finding with `likely` or `confirmed` confidence, a breaking change without a migration path, an irreversible migration without a plan, or deleted tests that covered behaviour still present.
- **MERGE AFTER CHANGES**: `medium` findings, `critical` or `high` findings that are only `possible` (until answered), or open questions the author must answer.
- **MERGE**: only `low`/`info` comments or none.

Each comment is anchored to a path and a line **of the new file** (or of the old file for deleted lines), says what breaks and for whom, and proposes the change, as a suggestion block when it is small. Put questions to the author as questions, not as findings. Mention what is good in the PR in one line when it helps the author keep it.

Do not edit files or push to the PR branch. Post comments on the PR only when the user asks; then follow the platform's API and keep one comment per finding.

## Rules
- Review the diff, not the repository: no comment on code the change neither touches nor breaks.
- Never invent line numbers, callers, test results or CVEs. Quote what you saw or ran.
- A risk is a concrete failure after merge, not a style preference; nits go in one grouped `low` line, or not at all if the project has a formatter. Debug leftovers are not nits: they are always reported (step 4).
- Respect the project's conventions (`CONTRIBUTING`, PR template, linters, `CLAUDE.md`/`AGENTS.md`) over generic preferences.
- Large PRs: report the top 10 findings by severity × confidence, give counts for the rest, and recommend splitting if the diff mixes unrelated changes.
