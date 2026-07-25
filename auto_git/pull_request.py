"""GitHub Pull Request creation via GitHub CLI or browser fallback."""

import subprocess
import sys
import webbrowser
from typing import Optional, Tuple

from auto_git.colors import Colors, colorize
from auto_git.remote import (
    check_remote_exists,
    get_github_repo_url,
)
from auto_git.utils import run_command


def build_pr_compare_url(source: str, target: str) -> Optional[str]:
    """Returns the GitHub compare URL for creating a PR, or None if remote URL is unavailable."""
    repo_url = get_github_repo_url()
    if repo_url:
        return f"{repo_url}/compare/{target}...{source}?expand=1"
    return None


def create_pr_via_gh(source: str, target: str) -> Tuple[bool, str]:
    """Creates a Pull Request via the GitHub CLI. Returns (success, message)."""
    try:
        result = subprocess.run(
            ["gh", "pr", "create", "--base", target, "--head", source],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            return True, result.stdout.strip()
        return False, result.stderr.strip()
    except Exception as e:
        return False, str(e)


def create_pull_request(source_branch: str, target_branch: str) -> None:
    """Creates a Pull Request link or triggers GitHub CLI to create one."""
    print(colorize("\n--- Pull Request Creation ---", Colors.HEADER))

    if not check_remote_exists("origin"):
        print(
            colorize(
                "No remote 'origin' configured. Cannot create a Pull Request on GitHub.",
                Colors.WARNING,
            )
        )
        return

    # Allow user to change target branch interactively if running interactively
    if sys.stdin.isatty():
        try:
            user_target = input(
                colorize(
                    f"Target branch [Default: '{target_branch}']: ", Colors.BOLD
                )
            ).strip()
            if user_target:
                target_branch = user_target
        except KeyboardInterrupt:
            print(colorize("\nPull Request target selection skipped.", Colors.WARNING))
            return

    if source_branch == target_branch:
        print(
            colorize(
                "Cannot create Pull Request: The target branch is the same "
                f"as the source branch ('{source_branch}').",
                Colors.WARNING,
            )
        )
        return

    # 1. Check if gh CLI is installed and authenticated
    gh_cli_available = False
    stdout, _, code = run_command(["gh", "--version"], check=False)
    if code == 0:
        auth_stdout, _, auth_code = run_command(["gh", "auth", "status"], check=False)
        if auth_code == 0:
            gh_cli_available = True

    if gh_cli_available:
        print(colorize("GitHub CLI (gh) detected and authenticated.", Colors.OKGREEN))
        choice = (
            input(
                colorize(
                    "Would you like to create the Pull Request via GitHub CLI? [Y/n]: ",
                    Colors.BOLD,
                )
            )
            .strip()
            .lower()
        )
        if choice not in ["n", "no"]:
            print(
                colorize(
                    f"Launching GitHub CLI to create PR from '{source_branch}' "
                    f"to '{target_branch}'...",
                    Colors.OKBLUE,
                )
            )
            try:
                subprocess.run(
                    ["gh", "pr", "create", "--base", target_branch, "--head", source_branch],
                    check=False,
                )
                return
            except Exception as e:
                print(
                    colorize(
                        f"GitHub CLI call failed: {e}. Falling back to browser URL link.",
                        Colors.WARNING,
                    )
                )

    # 2. Browser fallback link
    repo_url = get_github_repo_url()
    if repo_url:
        compare_url = f"{repo_url}/compare/{target_branch}...{source_branch}?expand=1"
        print(
            colorize(
                "\nUse the following link to create the Pull Request directly in your browser:",
                Colors.OKGREEN,
            )
        )
        print(colorize(compare_url, Colors.BOLD + Colors.OKBLUE))

        try:
            webbrowser.open(compare_url)
            print(
                colorize(
                    "Opened the browser link to create the Pull Request.", Colors.OKGREEN
                )
            )
        except Exception:
            pass
    else:
        print(
            colorize(
                "Could not parse remote URL to generate GitHub compare link.",
                Colors.WARNING,
            )
        )
