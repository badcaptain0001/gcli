#!/usr/bin/env python3
"""Git Workflow Automator (GWA)

MVP commands:
- start: create a branch with team naming rules
- commit: suggest commit messages and commit staged changes
- sync: fetch + rebase current branch on remote
- pr: generate PR title/body and optionally create PR with gh CLI
- doctor: inspect repository health and optionally run safe fixes
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

try:
    import tomllib as toml_loader  # Python 3.11+
except Exception:  # pragma: no cover
    try:
        import tomli as toml_loader  # Python <3.11
    except Exception:
        toml_loader = None


@dataclass
class TeamStyle:
    commit_style: str = "conventional"  # conventional | plain
    branch_format: str = "{type}/{ticket}-{slug}"
    ticket_required: bool = False


def run(cmd: List[str], check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        check=check,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )


def run_git(args: List[str], check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    return run(["git", *args], check=check, capture=capture)


def has_cmd(name: str) -> bool:
    from shutil import which

    return which(name) is not None


def in_git_repo() -> bool:
    try:
        run_git(["rev-parse", "--is-inside-work-tree"], capture=True)
        return True
    except subprocess.CalledProcessError:
        return False


def repo_root() -> Path:
    out = run_git(["rev-parse", "--show-toplevel"], capture=True).stdout.strip()
    return Path(out)


def load_style(root: Path) -> TeamStyle:
    cfg = root / ".gwa.toml"
    if not cfg.exists() or toml_loader is None:
        return TeamStyle()
    try:
        data = toml_loader.loads(cfg.read_text())
    except Exception:
        return TeamStyle()

    section = data.get("team_style", {}) if isinstance(data, dict) else {}
    return TeamStyle(
        commit_style=str(section.get("commit_style", "conventional")),
        branch_format=str(section.get("branch_format", "{type}/{ticket}-{slug}")),
        ticket_required=bool(section.get("ticket_required", False)),
    )


def slugify(text: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower())
    value = value.strip("-")
    return value[:50] if value else "change"


def confirm(msg: str, yes: bool) -> bool:
    if yes:
        return True
    answer = input(f"{msg} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def current_branch() -> str:
    cp = run_git(["symbolic-ref", "--short", "HEAD"], check=False, capture=True)
    if cp.returncode == 0 and cp.stdout.strip():
        return cp.stdout.strip()
    return "HEAD"


def has_head_commit() -> bool:
    cp = run_git(["rev-parse", "--verify", "HEAD"], check=False, capture=True)
    return cp.returncode == 0


def upstream_branch() -> Optional[str]:
    cp = run_git(["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"], check=False, capture=True)
    if cp.returncode != 0:
        return None
    return cp.stdout.strip()


def default_base_branch() -> str:
    cp = run_git(["symbolic-ref", "refs/remotes/origin/HEAD"], check=False, capture=True)
    if cp.returncode == 0:
        ref = cp.stdout.strip()
        if ref.startswith("refs/remotes/origin/"):
            return ref.replace("refs/remotes/origin/", "", 1)
    for candidate in ["main", "master", "develop"]:
        cp2 = run_git(["show-ref", f"refs/remotes/origin/{candidate}"], check=False, capture=True)
        if cp2.returncode == 0:
            return candidate
    return "main"


def staged_files() -> List[str]:
    out = run_git(["diff", "--cached", "--name-only"], capture=True).stdout.strip()
    return [line for line in out.splitlines() if line]


def staged_diff(limit: int = 4000) -> str:
    diff = run_git(["diff", "--cached", "--", "."], capture=True).stdout
    return diff[:limit]


def infer_change_type(files: List[str]) -> str:
    names = " ".join(files).lower()
    if any(x in names for x in ["test", "spec"]):
        return "test"
    if any(x in names for x in ["readme", "docs", "changelog"]):
        return "docs"
    if any(x in names for x in ["ci", "workflow", "docker", "infra", "deploy"]):
        return "chore"
    return "feat"


def heuristic_commit_suggestions(files: List[str], style: TeamStyle) -> List[str]:
    base = infer_change_type(files)
    summary = "update " + (", ".join(files[:2]) if files else "project files")
    if len(files) > 2:
        summary += f" (+{len(files)-2} more)"

    if style.commit_style == "plain":
        return [
            summary,
            f"refine {summary}",
            f"apply changes to {len(files) if files else 'multiple'} files",
        ]

    return [
        f"{base}: {summary}",
        f"chore: tidy repository updates ({len(files)} files)",
        f"refactor: improve workflow across changed files",
    ]


def run_copilot_suggest(prompt: str) -> Optional[str]:
    if not has_cmd("gh"):
        return None
    # Best-effort call; CLI flags can vary by version.
    attempts = [
        ["gh", "copilot", "suggest", prompt],
        ["gh", "copilot", "suggest", "-t", "shell", prompt],
    ]
    for cmd in attempts:
        cp = run(cmd, check=False, capture=True)
        if cp.returncode == 0 and cp.stdout.strip():
            return cp.stdout.strip()
    return None


def copilot_commit_suggestions(files: List[str], diff: str, style: TeamStyle) -> Optional[List[str]]:
    style_hint = "Conventional Commits" if style.commit_style == "conventional" else "plain concise"
    prompt = textwrap.dedent(
        f"""
        Generate exactly 3 git commit message suggestions.
        Style: {style_hint}
        Changed files: {', '.join(files[:20])}
        Diff excerpt:
        {diff[:2500]}
        Output format: numbered list only, each under 72 chars when possible.
        """
    ).strip()

    out = run_copilot_suggest(prompt)
    if not out:
        return None

    suggestions: List[str] = []
    for line in out.splitlines():
        clean = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip()
        if clean:
            suggestions.append(clean)
    uniq = []
    for msg in suggestions:
        if msg not in uniq:
            uniq.append(msg)
        if len(uniq) == 3:
            break
    return uniq if len(uniq) >= 1 else None


def parse_title_body(raw: str) -> Tuple[str, str]:
    lines = [ln.rstrip() for ln in raw.splitlines()]
    lines = [ln for ln in lines if ln.strip()]
    if not lines:
        return ("Update project", "Auto-generated PR description.")
    title = lines[0].lstrip("-#0123456789. ").strip()
    body = "\n".join(lines[1:]).strip() or "Auto-generated PR description."
    return (title[:100], body)


def generate_pr_content(base: str, head: str, files: List[str], commits: List[str]) -> Tuple[str, str]:
    commit_lines = "\n- ".join(commits[:20]) if commits else "(no commits found)"
    file_lines = "\n- ".join(files[:50]) if files else "(no files found)"
    prompt = textwrap.dedent(
        f"""
        Draft a pull request title and body.
        Base branch: {base}
        Head branch: {head}
        Commits:
        - {commit_lines}
        Changed files:
        - {file_lines}

        Output:
        Line 1 = concise PR title.
        Remaining lines = markdown PR body with sections: Summary, Changes, Testing, Risks.
        """
    ).strip()
    out = run_copilot_suggest(prompt)
    if out:
        return parse_title_body(out)

    title = f"{head}: update {len(files)} files"
    body = textwrap.dedent(
        f"""
        ## Summary
        Automated PR draft from GWA.

        ## Changes
        {os.linesep.join(f"- {f}" for f in files[:30])}

        ## Testing
        - Manual smoke check

        ## Risks
        - Review changes before merge
        """
    ).strip()
    return (title, body)


def cmd_start(args: argparse.Namespace, style: TeamStyle) -> int:
    ticket = (args.ticket or "").strip()
    if style.ticket_required and not ticket:
        print("Ticket is required by team style. Pass --ticket.", file=sys.stderr)
        return 2

    ticket_value = ticket if ticket else "task"
    slug = slugify(args.name)
    branch_type = args.type
    branch = style.branch_format.format(type=branch_type, ticket=ticket_value, slug=slug)
    branch = re.sub(r"/+", "/", branch)
    branch = re.sub(r"[^a-zA-Z0-9._/-]+", "-", branch)

    if args.dry_run:
        print(f"[dry-run] Would create branch: {branch}")
        return 0

    if not confirm(f"Create and switch to branch '{branch}'?", args.yes):
        print("Canceled.")
        return 1

    run_git(["checkout", "-b", branch])
    print(f"Created branch: {branch}")
    return 0


def choose_suggestion(suggestions: List[str]) -> Optional[str]:
    print("Commit message suggestions:")
    for idx, msg in enumerate(suggestions, start=1):
        print(f"  {idx}. {msg}")
    print("  c. Custom message")

    choice = input("Choose [1/2/3/c]: ").strip().lower()
    if choice in {"1", "2", "3"}:
        pos = int(choice) - 1
        if pos < len(suggestions):
            return suggestions[pos]
    if choice == "c":
        return input("Enter commit message: ").strip()
    return None


def cmd_commit(args: argparse.Namespace, style: TeamStyle) -> int:
    files = staged_files()
    if not files:
        print("No staged changes. Stage files first (git add ...).", file=sys.stderr)
        return 2

    message = args.message
    if not message:
        diff = staged_diff()
        suggestions = None
        if not args.no_copilot:
            suggestions = copilot_commit_suggestions(files, diff, style)
        if not suggestions:
            suggestions = heuristic_commit_suggestions(files, style)

        if args.non_interactive:
            message = suggestions[0]
        else:
            selected = choose_suggestion(suggestions)
            if not selected:
                print("Canceled.")
                return 1
            message = selected

    if args.dry_run:
        print(f"[dry-run] Would run: git commit -m {shlex.quote(message)}")
        return 0

    if not confirm(f"Commit with message: '{message}'?", args.yes):
        print("Canceled.")
        return 1

    run_git(["commit", "-m", message])
    print("Commit created.")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    if not has_head_commit():
        print("No commits found on current branch. Create an initial commit first.", file=sys.stderr)
        return 2

    branch = current_branch()
    upstream = upstream_branch() or f"origin/{branch}"

    if args.dry_run:
        print("[dry-run] Would run: git fetch --all --prune")
        print(f"[dry-run] Would run: git rebase {upstream}")
        return 0

    if not confirm(f"Sync branch '{branch}' by rebasing onto '{upstream}'?", args.yes):
        print("Canceled.")
        return 1

    run_git(["fetch", "--all", "--prune"])
    cp = run_git(["rebase", upstream], check=False, capture=True)
    if cp.returncode != 0:
        print("Rebase encountered conflicts.", file=sys.stderr)
        unmerged = run_git(["diff", "--name-only", "--diff-filter=U"], check=False, capture=True).stdout.strip()
        if unmerged:
            print("Conflicting files:")
            for f in unmerged.splitlines():
                print(f"- {f}")
        print("Resolve conflicts, then run: git rebase --continue")
        return cp.returncode

    print("Sync complete.")
    return 0


def cmd_pr(args: argparse.Namespace) -> int:
    if not has_head_commit():
        print("No commits found on current branch. Create an initial commit first.", file=sys.stderr)
        return 2

    branch = current_branch()
    base = args.base or default_base_branch()

    files_raw = run_git(["diff", "--name-only", f"origin/{base}...HEAD"], check=False, capture=True).stdout.strip()
    files = [ln for ln in files_raw.splitlines() if ln]
    commits_raw = run_git(["log", "--pretty=format:%s", f"origin/{base}..HEAD"], check=False, capture=True).stdout.strip()
    commits = [ln for ln in commits_raw.splitlines() if ln]

    title, body = generate_pr_content(base, branch, files, commits)
    body_path = repo_root() / ".gwa_pr_body.md"
    body_path.write_text(body + "\n")

    print(f"Proposed title: {title}")
    print(f"Draft body file: {body_path}")

    if args.dry_run:
        print(f"[dry-run] Would run gh pr create --base {base} --title <title> --body-file {body_path}")
        return 0

    if not has_cmd("gh"):
        print("gh CLI not found. Use the generated title/body manually.")
        return 0

    if args.print_only:
        print("PR draft generated only (--print-only).")
        return 0

    if not confirm("Create PR now with gh CLI?", args.yes):
        print("Skipped PR creation.")
        return 0

    run(["gh", "pr", "create", "--base", base, "--title", title, "--body-file", str(body_path)])
    print("PR created.")
    return 0


def doctor_checks() -> List[Tuple[str, str, str]]:
    checks: List[Tuple[str, str, str]] = []  # (status, issue, suggestion)

    cp = run_git(["symbolic-ref", "-q", "HEAD"], check=False, capture=True)
    if cp.returncode != 0:
        checks.append(("WARN", "Detached HEAD", "Create a branch: git checkout -b <name>"))
    else:
        checks.append(("OK", "HEAD attached to branch", ""))

    upstream = upstream_branch()
    if not upstream:
        checks.append(("WARN", "No upstream tracking branch", "Set upstream: git push -u origin <branch>"))
    else:
        cp2 = run_git(["rev-list", "--left-right", "--count", f"{upstream}...HEAD"], check=False, capture=True)
        if cp2.returncode == 0:
            left, right = cp2.stdout.strip().split()
            behind, ahead = int(left), int(right)
            if ahead > 0 and behind > 0:
                checks.append(("WARN", f"Branch diverged (ahead {ahead}, behind {behind})", f"Rebase: git rebase {upstream}"))
            elif ahead > 0:
                checks.append(("WARN", f"Unpushed commits: {ahead}", "Push: git push"))
            elif behind > 0:
                checks.append(("WARN", f"Behind upstream by {behind}", "Pull with rebase: git pull --rebase"))
            else:
                checks.append(("OK", "Branch in sync with upstream", ""))

    dirty = run_git(["status", "--porcelain"], capture=True).stdout.strip()
    if dirty:
        checks.append(("WARN", "Working tree has uncommitted changes", "Commit/stash/discard before risky operations"))
    else:
        checks.append(("OK", "Working tree clean", ""))

    root = repo_root()
    git_dir = root / ".git"
    if (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists() or (git_dir / "MERGE_HEAD").exists():
        checks.append(("WARN", "Merge/rebase in progress", "Resolve state before proceeding"))
    else:
        checks.append(("OK", "No merge/rebase in progress", ""))

    return checks


def cmd_doctor(args: argparse.Namespace) -> int:
    checks = doctor_checks()
    worst = 0
    for status, issue, suggestion in checks:
        print(f"[{status}] {issue}")
        if suggestion:
            print(f"  -> {suggestion}")
        if status == "WARN":
            worst = 1

    if not args.fix:
        return worst

    branch = current_branch()
    upstream = upstream_branch()
    if upstream:
        cp = run_git(["rev-list", "--left-right", "--count", f"{upstream}...HEAD"], check=False, capture=True)
        if cp.returncode == 0:
            left, right = cp.stdout.strip().split()
            behind, ahead = int(left), int(right)
            if behind > 0 and ahead == 0 and confirm("Auto-fix: pull with rebase?", args.yes):
                run_git(["pull", "--rebase"])
                print("Applied: git pull --rebase")
            elif ahead > 0 and behind == 0 and confirm("Auto-fix: push commits now?", args.yes):
                run_git(["push"])
                print("Applied: git push")
            elif ahead > 0 and behind > 0 and confirm(f"Auto-fix: rebase onto {upstream}?", args.yes):
                run_git(["rebase", upstream])
                print(f"Applied: git rebase {upstream}")
    else:
        if confirm(f"Auto-fix: set upstream to origin/{branch}?", args.yes):
            run_git(["push", "-u", "origin", branch])
            print(f"Applied: git push -u origin {branch}")

    return 0


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gwa", description="Git Workflow Automator")
    parser.add_argument("--yes", action="store_true", help="Skip confirmations")
    parser.add_argument("--dry-run", action="store_true", help="Show actions without mutating git state")

    sub = parser.add_subparsers(dest="command", required=True)

    p_start = sub.add_parser("start", help="Create and switch to a branch")
    p_start.add_argument("name", help="Short description used in branch slug")
    p_start.add_argument("--ticket", help="Ticket id, e.g. PROJ-123")
    p_start.add_argument("--type", default="feat", choices=["feat", "fix", "chore", "docs", "refactor", "test"], help="Branch type")

    p_commit = sub.add_parser("commit", help="Suggest and create commit message")
    p_commit.add_argument("-m", "--message", help="Commit message override")
    p_commit.add_argument("--no-copilot", action="store_true", help="Disable gh copilot suggestions")
    p_commit.add_argument("--non-interactive", action="store_true", help="Use first suggestion automatically")

    p_sync = sub.add_parser("sync", help="Fetch and rebase current branch")

    p_pr = sub.add_parser("pr", help="Generate PR draft and optionally create PR")
    p_pr.add_argument("--base", help="Base branch (default: remote default)")
    p_pr.add_argument("--print-only", action="store_true", help="Generate title/body but do not create PR")

    p_doc = sub.add_parser("doctor", help="Check repository health")
    p_doc.add_argument("--fix", action="store_true", help="Attempt safe automatic fixes")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)

    if not in_git_repo():
        print("Not inside a git repository.", file=sys.stderr)
        return 2

    style = load_style(repo_root())

    try:
        if args.command == "start":
            return cmd_start(args, style)
        if args.command == "commit":
            return cmd_commit(args, style)
        if args.command == "sync":
            return cmd_sync(args)
        if args.command == "pr":
            return cmd_pr(args)
        if args.command == "doctor":
            return cmd_doctor(args)
        parser.print_help()
        return 2
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip() if getattr(exc, "stderr", None) else ""
        if stderr:
            print(stderr, file=sys.stderr)
        else:
            print(f"Command failed: {exc.cmd}", file=sys.stderr)
        return exc.returncode or 1


if __name__ == "__main__":
    raise SystemExit(main())
