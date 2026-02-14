# Git Workflow Automator (GWA)

A lightweight CLI that automates repetitive Git workflows with safe confirmations, team style rules, and optional GitHub Copilot CLI assistance.

## Why this project
Teams lose time on repetitive git operations: naming branches, writing consistent commit messages, syncing branches, and preparing PR descriptions. GWA compresses these into one tool with guardrails.

## Features
- `gwa start` - create branch names using team style templates
- `gwa commit` - generate commit message suggestions from staged changes (Copilot-powered when available)
- `gwa sync` - run `fetch + rebase` with conflict hints
- `gwa pr` - draft PR title/body from branch history and changed files, then optionally open PR
- `gwa doctor` - detect risky repository states and suggest/perform safe fixes

## Requirements
- Python 3.11+
- Git
- Optional: GitHub CLI + Copilot extension for AI suggestions

## Quick start
```bash
git clone <your-repo-url>
cd gcli
python3 ./gwa.py --help
```

Optional shell alias:
```bash
alias gwa='python3 /absolute/path/to/gcli/gwa.py'
```

## Usage
### 1) Start a branch
```bash
gwa start "add smart commit flow" --ticket PROJ-42 --type feat
```

### 2) Commit staged changes
```bash
git add .
gwa commit
```

Non-interactive:
```bash
gwa commit --non-interactive --yes
```

### 3) Sync with remote
```bash
gwa sync
```

### 4) Draft PR
```bash
gwa pr --print-only
# or create immediately
gwa pr --yes
```

### 5) Health check
```bash
gwa doctor
gwa doctor --fix
```

## Team style config
Create `.gwa.toml` in repo root:

```toml
[team_style]
commit_style = "conventional"   # conventional | plain
branch_format = "{type}/{ticket}-{slug}"
ticket_required = false
```

Placeholders for `branch_format`:
- `{type}`: `feat`, `fix`, `chore`, etc.
- `{ticket}`: ticket ID (or `task` fallback)
- `{slug}`: slugified branch name input

## Copilot CLI integration
GWA uses `gh copilot suggest` when available to:
- propose commit message options from staged diffs
- draft PR title/body from commit history and changed files

If Copilot CLI is unavailable, GWA falls back to deterministic local heuristics.

## Judging criteria mapping
### Use of GitHub Copilot CLI
- Embedded AI-assisted commit and PR generation.
- Includes optional prompts in `COPILOT_LOG.md`.

### Usability / UX
- Confirmations before mutating commands.
- `--dry-run` and `--yes` for safety and automation.
- `doctor` command for diagnostics and guided fixes.

### Originality / Creativity
- Team style engine (`.gwa.toml`) allows workflow customization without code changes.
- Risk-aware git automation in a compact CLI.

## Demo script (2-3 minutes)
1. `gwa start "improve login flow" --ticket APP-101`
2. edit any file + `git add .`
3. `gwa commit` (show Copilot suggestion selection)
4. `gwa sync`
5. `gwa pr --print-only` (show generated PR body)
6. `gwa doctor`

## Notes
- For official PR creation, ensure `gh auth login` is complete and repo has remote origin.
- `gwa pr` writes draft markdown to `.gwa_pr_body.md`.
