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
- Python 3.9+
- Git
- Optional: GitHub CLI + Copilot extension for AI suggestions

## Install
### Option 1: pipx (recommended)
```bash
git clone https://github.com/badcaptain0001/gcli.git
cd gcli
pipx install .
```

### Option 2: pip
```bash
git clone https://github.com/badcaptain0001/gcli.git
cd gcli
python3 -m pip install --user .
```
If `gwa` is not found after install, add this to your shell profile:
```bash
export PATH="$(python3 -m site --user-base)/bin:$PATH"
```

### Option 3: editable dev install
```bash
git clone https://github.com/badcaptain0001/gcli.git
cd gcli
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip setuptools wheel
python -m pip install -e .
```

### Option 4: Homebrew (after release)
1. Create a git tag/release (for example `v0.1.0`).
2. Download release tarball and compute SHA:
```bash
./scripts/print_sha256.sh gcli-0.1.0.tar.gz
```
3. Replace `sha256` in `Formula/gwa.rb`.
4. Publish formula in a Homebrew tap repo and install:
```bash
brew tap rishabh/tap https://github.com/rishabh/homebrew-tap
brew install gwa
```

### Option 5: PyPI (after publish)
```bash
pipx install git-workflow-automator
# or
python3 -m pip install git-workflow-automator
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
- Formula file for Homebrew is at `Formula/gwa.rb`.
