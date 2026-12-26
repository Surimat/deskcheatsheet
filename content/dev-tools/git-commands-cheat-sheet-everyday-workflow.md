---
title: "Git Everyday Commands Cheat Sheet: Branch, Stash, Rebase & Log"
slug: "git-commands-cheat-sheet-everyday-workflow"
category: "dev-tools"
description: "Master everyday Git workflows with this zero-fluff cheat sheet covering branch management, stashing, interactive rebasing, log filtering, and cherry-picking."
date: "2026-12-26"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "git commands cheat sheet"
  - "git branch"
  - "git stash"
  - "git rebase"
  - "git log"
  - "git workflow"
pin_highlights:
  - "Master everyday Git branching, stashing, and interactive rebasing workflows."
  - "Quickly isolate commits and history using git log and git cherry-pick."
  - "Eliminate merge conflict errors with precise, step-by-step terminal commands."
---

Efficient version control relies on mastering a core set of daily Git commands for context switching, history cleaning, and code integration. This cheat sheet delivers direct, production-ready sequences to keep your repository clean and your workflow frictionless.

## Quick Reference: Everyday Git Operations

| Action | Command | Description | Example |
| :--- | :--- | :--- | :--- |
| Switch & Create | `git switch -c <branch>` | Create and switch to a new feature branch | `git switch -c feature/auth` |
| Save Changes | `git stash push -m <msg>` | Temporarily shelve uncommitted work with a label | `git stash push -m "WIP login UI"` |
| Clean History | `git rebase -i <commit>` | Interactively combine, edit, or reorder commits | `git rebase -i HEAD~3` |
| Compact Log | `git log --oneline` | View abbreviated, single-line commit history | `git log --oneline -n 10` |
| Apply Commit | `git cherry-pick <hash>` | Port a specific commit into your current branch | `git cherry-pick a1b2c3d` |

## Step-by-Step Daily Workflows

### 1. Feature Branch Creation and Management
Isolating new work prevents polluting the main codebase with untested changes. Use modern switch commands to manage your branches cleanly.

```bash
git switch main
git pull origin main
git switch -c feature/payment-gateway
```

### 2. Stashing Unfinished Work Safely
When an urgent bug forces you to switch context instantly, save your working directory state without committing half-baked code.

```bash
git stash push -m "Saving incomplete checkout form"
git status
# Complete your hotfix, then restore your work:
git stash list
git stash pop stash@{0}
```

### 3. Cleaning Commit History with Rebase
Combine messy, granular work-in-progress commits into a single cohesive commit before opening a pull request.

```bash
git log --oneline
git rebase -i HEAD~4
# In the editor, change 'pick' to 'squash' or 's' for intermediate commits
git push origin feature/payment-gateway --force-with-lease
```

### 4. Extracting Specific Changes with Cherry-Pick
Apply a specific bug fix commit from another branch directly into your current release branch without merging the entire feature tree.

```bash
git switch release/v1.2
git log --oneline --all --grep="fix"
git cherry-pick 9f8e7d6
```

## Common Git Troubleshooting

| Issue | Root Cause | Corrective Action |
| :--- | :--- | :--- |
| Detached HEAD state | Checking out a raw commit hash instead of a branch | Run `git switch -c recovery-branch` to save your state. |
| Rebase conflicts | Overlapping changes between your branch and upstream | Resolve conflicts in files, run `git add .`, then `git rebase --continue`. |
| Stash stash@{0} conflicts | Applying a stash to a divergent codebase | Use `git stash branch new-branch-name` to resolve safely in a sandbox. |

> **Pro Tip:** Always use `git push origin <branch> --force-with-lease` instead of standard `--force` during rebases. This safeguard ensures you never overwrite a teammate's remote work if they pushed updates while you were rebasing.

## Frequently Asked Questions

### What is the difference between git switch and git checkout?
`git switch` was introduced in Git 2.23 to handle branch switching and creation exclusively, separating it from file-level restoration tasks handled by `git checkout`. Using `git switch` reduces syntax ambiguity and prevents accidental file resets.

### How do I undo the last commit without losing my code?
Run `git reset --soft HEAD~1` to remove the most recent commit while keeping all your modified files staged and ready in your working directory. If you want to unstage the changes as well, use `git reset HEAD~1`.

### Can I recover a dropped git stash?
Yes. If you accidentally delete or drop a stash, list all dangling commits in your repository object database using `git fsck --unreachable | grep commit` and inspect them with `git log --graph --merges --oneline` or `git show <hash>` before reapplying.

### Why should I use interactive rebase before merging?
Interactive rebase allows you to squash redundant "typo fix" or "WIP" commits into a single clean commit with a descriptive message. This practice maintains a pristine, readable git history that makes code reviews and future debugging significantly easier.
