"""Git repository status parsing, conflict detection, and branch queries."""

import os
import subprocess
from datetime import datetime
from typing import List, Tuple

from auto_git.colors import Colors, colorize
from auto_git.remote import check_remote_exists
from auto_git.utils import run_command

CONFLICT_STATUSES = {"UU", "AA", "DD", "AU", "UA", "DU", "UD"}


def is_merge_conflict_status(status: str) -> bool:
    """Checks if a git status code represents an unmerged conflict state."""
    clean_status = status.strip()
    return clean_status in CONFLICT_STATUSES or "U" in status


def parse_porcelain_z(raw_output: str) -> List[Tuple[str, str]]:
    """Parses NUL-terminated output from `git status -z --porcelain`.

    Handles spaces, quotes, Unicode characters, and renames/copies without shell escaping issues.
    """
    if not raw_output:
        return []

    parts = raw_output.split("\x00")
    changes = []
    i = 0
    while i < len(parts):
        part = parts[i]
        if not part:
            i += 1
            continue

        status = part[:2]
        if len(part) < 3:
            i += 1
            continue

        path = part[3:]

        # In git status -z --porcelain, renames ('R') and copies ('C') have the target path
        # followed immediately by a second NUL-terminated string with original source path.
        if "R" in status or "C" in status:
            if i + 1 < len(parts):
                source_path = parts[i + 1]
                path = f"{source_path} -> {path}"
                i += 1

        changes.append((status, path))
        i += 1

    return changes


def get_git_status() -> List[Tuple[str, str]]:
    """Returns a list of tuples containing (status_code, file_path) using NUL termination."""
    try:
        result = subprocess.run(
            ["git", "status", "-z", "--porcelain"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if result.returncode != 0 or not result.stdout:
            return []
        return parse_porcelain_z(result.stdout)
    except Exception:
        return []


def check_merge_conflicts(changes: List[Tuple[str, str]]) -> List[str]:
    """Returns a list of files that have unmerged conflicts."""
    return [path for status, path in changes if is_merge_conflict_status(status)]


def get_current_branch() -> str:
    """Retrieves the name of the current active branch."""
    stdout, _, _ = run_command(["git", "branch", "--show-current"])
    if not stdout:
        # Fallback for older git versions
        stdout, _, _ = run_command(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    return stdout


def is_detached_head() -> bool:
    """Checks if the repository is in a detached HEAD state."""
    _, _, code = run_command(["git", "symbolic-ref", "-q", "HEAD"], check=False)
    return code != 0


def get_default_branch() -> str:
    """Attempts to find the default branch name of the repository (e.g. main or master)."""
    # 1. Check origin/HEAD
    stdout, _, _ = run_command(
        ["git", "symbolic-ref", "refs/remotes/origin/HEAD"], check=False
    )
    if stdout:
        return stdout.split("/")[-1]

    # 2. Check remote show origin
    if check_remote_exists("origin"):
        stdout, _, _ = run_command(["git", "remote", "show", "origin"], check=False)
        for line in stdout.split("\n"):
            if "HEAD branch:" in line:
                return line.split("HEAD branch:")[-1].strip()

    # 3. Check local branches
    for b in ["main", "master", "develop"]:
        _, _, code = run_command(["git", "rev-parse", "--verify", b], check=False)
        if code == 0:
            return b

    return "main"


def print_status_summary(changes: List[Tuple[str, str]]) -> None:
    """Prints a structured summary of modified, added, deleted, renamed, and conflicting files."""
    print(colorize("\n--- Git Status Summary ---", Colors.HEADER))
    for status, path in changes:
        status_label = status.strip()
        if is_merge_conflict_status(status):
            color = Colors.FAIL
            label = "Conflict:"
        elif "M" in status:
            color = Colors.OKCYAN
            label = "Modified:"
        elif "A" in status or "?" in status:
            color = Colors.OKGREEN
            label = "Added/New:"
        elif "D" in status:
            color = Colors.FAIL
            label = "Deleted:"
        elif "R" in status:
            color = Colors.HEADER
            label = "Renamed:"
        elif "C" in status:
            color = Colors.OKBLUE
            label = "Copied:"
        else:
            color = Colors.WARNING
            label = f"Status ({status_label}):"

        print(f"  {colorize(label.ljust(12), color)} {path}")
    print()


def generate_auto_commit_message(changes: List[Tuple[str, str]]) -> str:
    """Generates a default timestamped commit message detailing changed files."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    modified_names = [
        os.path.basename(path.rsplit(" -> ", 1)[-1]) for _, path in changes[:3]
    ]
    files_desc = ", ".join(modified_names)
    if len(changes) > 3:
        files_desc += f" and {len(changes) - 3} more"
    return f"Auto-update ({timestamp}): {files_desc}"
