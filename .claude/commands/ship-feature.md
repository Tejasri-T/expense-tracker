---
description: Commit, push, open a PR, squash-merge it, and clean up after a feature is complete
argument-hint: [branch-name] [optional commit message]
allowed-tools: Read, Bash(git:*), Bash(ls:*), Bash(pytest:*), mcp__github__create_pull_request, mcp__github__merge_pull_request
disable-model-invocation: true
---

# Ship Feature

Ship the current feature: commit, push, PR, squash-merge, clean up.
Arguments: `$ARGUMENTS`

Report progress after each step using the ✓ lines shown. If any step fails, stop immediately, say which step failed and why, and do not run later steps.

## Step 1 — Identify the feature branch

```bash
git branch --show-current
```

Store the result as `<CURRENT_BRANCH>`.

- **Empty output (detached HEAD):** stop and tell me.
- **`main`:**
  - If `$ARGUMENTS` is empty, stop and ask me for a branch name. Never commit to main.
  - Otherwise, take the first word of `$ARGUMENTS` as the new branch name. The remaining words, if any, are the commit message override.
  - If `git branch --list <name>` shows the branch already exists, stop and ask me what to do.
  - Run `git checkout -b <name>` (uncommitted changes carry over), then set `<CURRENT_BRANCH>` to `<name>`.
- **Any other branch:** that is the feature branch. If `$ARGUMENTS` is non-empty, treat all of it as the commit message override.

## Step 2 — Pre-flight checks

```bash
git fetch origin
git status --short
git diff --staged
git diff
git log origin/main..HEAD --oneline
```

1. **Working tree:**
   - If there is nothing to commit and the log shows no commits ahead of `origin/main`, stop and tell me there is nothing to ship.
   - If there is nothing to commit but there are commits ahead, skip Step 4 and continue from Step 5.
2. **Risky files:** if `git status` shows untracked or modified files such as `.env`, `*.db`, `*.sqlite`, `__pycache__/`, `node_modules/`, or other secrets/build artifacts that are not covered by `.gitignore`, stop and ask me before staging anything.
3. **Tests:** run `pytest` if the project has tests. If any fail, stop. If there are no tests, say so and continue.
4. **Spec:** list `.claude/specs/` and read the spec for the current feature. If no matching spec exists, stop and ask me which spec to use.

## Step 3 — Generate the commit message

If I supplied a commit message override in Step 1, use it as-is. Otherwise generate a Conventional Commit message from the diffs and the spec.

Types: `feat` (new feature), `fix` (bug fix), `chore` (config or tooling), `docs` (documentation only).

Rules:
- Lowercase, no period at the end, under 72 characters
- Describe what the user can now do, not what the code does

Good: `feat: add delete expense button with confirmation dialog`
Bad: `feat: added DELETE route to app.py`

## Step 4 — Commit

```bash
git add -A
git commit -m "<message>"
```

Report: `✓ Committed — <message>`

## Step 5 — Push the feature branch

```bash
git push -u origin <CURRENT_BRANCH>
```

Report: `✓ Pushed — <CURRENT_BRANCH>`

## Step 6 — Create the pull request

Use the GitHub MCP `create_pull_request` tool to open a PR from `<CURRENT_BRANCH>` into `main`. Get the owner and repo from `git remote get-url origin`.

**Title:** plain-English feature name, no conventional-commit prefix.
Example: `Add delete expense functionality`

**Description:**

```markdown
## What this PR does
<one paragraph from the spec's overview section>

## Changes
<bullet list of every changed file with a one-line description>

## Definition of done
<copy the checklist from the spec. Check [x] only items you have actually
verified (tests run, behavior confirmed in the diff). Leave the rest
unchecked and tell me which ones.>

## How to test
1. Run `python app.py`
2. Log in as demo@spendly.com / demo123
3. <specific steps from the spec to verify this feature>
```

If PR creation fails, stop. Do not attempt to merge.

Report: `✓ PR created — <PR URL>`

## Step 7 — Squash-merge the pull request

Use the GitHub MCP `merge_pull_request` tool with `merge_method: squash`, using the PR title as the squash commit title.

**If the merge fails or does not report success** (conflicts, pending required checks, branch protection, missing approvals): stop here. Report the reason and the PR URL. Do **not** delete any branch and do **not** switch branches. The local branch may be the only copy of the work.

Report: `✓ PR squash-merged to main`

## Step 8 — Delete the remote branch

Only after a confirmed successful merge:

```bash
git push origin --delete <CURRENT_BRANCH>
```

If this fails because the branch was already auto-deleted by the repo settings, treat it as success.

Report: `✓ Remote branch deleted`

## Step 9 — Switch to main and sync

```bash
git checkout main
git pull origin main
```

Report: `✓ Switched to main — up to date`

## Step 10 — Delete the local feature branch

Only after Steps 7–9 succeeded. `-D` is required because a squash merge leaves the branch's original commits unmerged from git's point of view.

```bash
git branch -D <CURRENT_BRANCH>
```

Report: `✓ Local branch deleted`

## Final summary

Print:

```
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
/ship-feature complete
✓ Committed — <message>
✓ Pushed — <branch>
✓ PR created and squash-merged
✓ Remote branch deleted
✓ Switched to main
✓ Local branch deleted
Next: run /create-spec for the next feature
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
```

If Step 4 was skipped, replace the first line with `✓ Nothing new to commit — shipped existing commits`.

## Rules

- Never commit directly to `main`.
- Always squash-merge.
- Delete the remote and local branches only after a confirmed successful merge.
- Never stage files flagged in Step 2 without my approval.
- Never mark a Definition of done item as checked unless it was verified.
- If the GitHub MCP is not connected, stop and say: "GitHub MCP is not connected. Run /mcp to check connection."
- If a push fails for lack of an upstream, retry with `git push -u origin <CURRENT_BRANCH>`.