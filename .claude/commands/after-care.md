---
description: Commit, push the current feature branch (creating one if needed), then sync main and delete the branch
argument-hint: [feature-branch-name] [commit message]
allowed-tools: Bash(git status:*), Bash(git branch:*), Bash(git add:*), Bash(git commit:*), Bash(git push:*), Bash(git checkout:*), Bash(git pull:*), Bash(git diff:*), Bash(git log:*)
---

## Context

- Current branch: !`git branch --show-current`
- Git status: !`git status --short`

## Task

Ship the current feature branch. The main branch is always `main`. The feature branch name changes each time, so always detect it from the current branch above. Never hardcode it.

### Arguments

`$ARGUMENTS` is interpreted based on which branch I'm on:

- **On a feature branch:** the whole of `$ARGUMENTS` is the commit message (may be empty).
- **On `main`:** the first word of `$ARGUMENTS` is the new feature branch name, and the rest is the commit message (may be empty).

### Phase 1: Branch, commit and push

0. **Make sure I'm on a feature branch.**
   - If the current branch is empty/detached, stop and tell me.
   - If the current branch is `main`:
     - If `$ARGUMENTS` is empty (no feature branch name given), stop and tell me. Do not commit to main. Ask me for a branch name.
     - Otherwise, take the first word of `$ARGUMENTS` as the branch name. If a branch with that name already exists (`git branch --list <name>`), stop and ask me what to do.
     - Create and switch to it with `git checkout -b <name>`. My uncommitted changes carry over to the new branch. Then continue with the steps below, using the remaining words of `$ARGUMENTS` as the commit message.
   - If the current branch is anything else, it is the feature branch. Continue.
1. If there are no changes and nothing to push, say so and skip to Phase 2. (If a branch was just created in step 0 with no changes, delete it with `git checkout main` then `git branch -d <name>`, and tell me.)
2. Run `git add .`. Ignore LF/CRLF warnings; they are harmless.
3. Commit using the commit message from `$ARGUMENTS` (see Arguments above). If it is empty, write a short imperative message based on `git diff --cached --stat`.
4. Run `git push -u origin <current-branch>`.
5. Show me the "Create a pull request" URL from the push output, then **stop and wait**. Tell me to create and merge the PR on GitHub, and to reply "merged" when done.

### Phase 2: Cleanup (only after I confirm the PR is merged)

1. `git checkout main`
2. `git pull origin main`
3. `git branch -d <feature-branch>` (use `-d`, never `-D`). If Git refuses because the branch is not fully merged, do not force it. Report the error and ask me what to do.
4. Finish with a short summary: the commit hash, the branch pushed, main's new HEAD, and the branch deleted.

## Rules

- Never commit directly to `main`.
- Never force push, and never use `-D`.
- Only create a branch when I'm on `main` and I supplied a branch name in `$ARGUMENTS`. Never invent a branch name yourself.
- Stop and report on any error. Do not retry with a different approach without asking.