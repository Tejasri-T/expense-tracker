---
description: Commit, push the current feature branch, then sync main and delete the branch
argument-hint: [commit message]
allowed-tools: Bash(git status:*), Bash(git branch:*), Bash(git add:*), Bash(git commit:*), Bash(git push:*), Bash(git checkout:*), Bash(git pull:*), Bash(git diff:*), Bash(git log:*)
---

## Context

- Current branch: !`git branch --show-current`
- Git status: !`git status --short`

## Task

Ship the current feature branch. The main branch is always `main`. The feature branch name changes each time, so always detect it from the current branch above. Never hardcode it.

### Phase 1: Commit and push

1. If the current branch is `main` (or empty/detached), stop and tell me. Do not commit to main.
2. If there are no changes and nothing to push, say so and skip to Phase 2.
3. Run `git add .`. Ignore LF/CRLF warnings; they are harmless.
4. Commit using the message in `$ARGUMENTS`. If it is empty, write a short imperative message based on `git diff --cached --stat`.
5. Run `git push -u origin <current-branch>`.
6. Show me the "Create a pull request" URL from the push output, then **stop and wait**. Tell me to create and merge the PR on GitHub, and to reply "merged" when done.

### Phase 2: Cleanup (only after I confirm the PR is merged)

1. `git checkout main`
2. `git pull origin main`
3. `git branch -d <feature-branch>` (use `-d`, never `-D`). If Git refuses because the branch is not fully merged, do not force it. Report the error and ask me what to do.
4. Finish with a short summary: the commit hash, the branch pushed, main's new HEAD, and the branch deleted.

## Rules

- Never force push, and never use `-D`.
- Stop and report on any error. Do not retry with a different approach without asking.