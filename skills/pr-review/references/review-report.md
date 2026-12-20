# PR review report

This extends `report-format.md` (same conventions: severity and confidence from `severity-rubric.md`, minimal unified diffs, ordered by severity) with a merge verdict and comments anchored to the diff.

Anchoring: `path:LINE` is a line of the **new** file for added or changed code, and `path:LINE (old)` for a line that was deleted. These are the line numbers a PR comment API needs (`side: RIGHT` / `side: LEFT` on GitHub).

## Template

```markdown
## Summary
<2–4 sentences: what the PR does, the verdict, the single most important change to make before merge.>

**Verdict:** BLOCK | MERGE AFTER CHANGES | MERGE — <the findings or conditions that decided it>
**PR:** <link or base...head>   **Intent:** <one sentence from title/description>   **Size:** <files, +added −removed>
**Language(s):** <…>   **Ran:** <tests/linters/type checker actually run, or "static reading only">

## Risk map
| Area | Files | Risk | Notes |
|---|---|---|---|
| Data / migration | `migrations/0042_….py` | high | drops a column still read by `jobs/reconcile.py` |
| Public API | `api/refunds.py` | medium | request field renamed |
| Tests | `tests/test_refunds.py` | high | deleted |

## Findings

### R1 — <short title> · <severity> · <confidence> · <category from the checklist>
- **Where:** `path/to/file.ext:LINE` (function)
- **What changes after merge:** <old behaviour → new behaviour, for whom>
- **Trigger:** <concrete input, deploy step or caller that hits it>
- **Evidence:** <hunk excerpt ≤ 10 lines, caller outside the diff with `path:line`, tool output>
- **Suggested change:**
  ```suggestion
  <replacement lines, when small>
  ```
  or a minimal ```diff
- **Verify:** <test to add or command to run>

### R2 — …

## Questions for the author
1. <question that would change the verdict, and why it matters>

## Pre-existing (not introduced by this PR)
<only `high`+; one line each with `path:line`. They do not affect the verdict.>

## Not checked / limits
<What you could not see or run: other services, production data sizes, CI, the rest of the repository when only a diff was given.>
```

Conventions:
- Number findings `R1…Rn` in descending severity × confidence.
- Group repeated small issues (debug prints, nits) into one `low` finding listing the lines.
- One line of what the PR does well is allowed in the Summary; do not pad.
- **For a PR comment:** post the Summary with the verdict as the review body and each finding as an inline comment on its anchor line; questions go in the review body. Request changes only when the verdict is BLOCK and the user asked you to post.
