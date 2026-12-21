---
description: Review staged changes with the read-only reviewer subagent
---

1. Run `git diff --cached --stat` and `git diff --cached` from the repository
   root. If nothing is staged, say so and stop.
2. Launch the `reviewer` subagent with the full staged diff, the list of changed
   files, and this instruction: review for correctness, regressions,
   placement-register/policy invariants, schema safety, auth/security, and
   frontend contract issues; report findings in severity order with `file:line`
   references and a verdict.
3. Present the reviewer's findings unchanged. Do not edit files or unstage
   anything.

If `$ARGUMENTS` is provided, treat it as a path filter for
`git diff --cached -- $ARGUMENTS`.
