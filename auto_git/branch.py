"""Branch creation, switching, feature branch movement, and detached HEAD handling."""

import sys
from datetime import datetime
from typing import List, Optional, Tuple

from auto_git.colors import Colors, colorize
from auto_git.git_ops import get_current_branch, get_git_status, is_detached_head
from auto_git.remote import check_remote_exists
from auto_git.utils import run_command


def list_local_branches() -> List[str]:
    """Returns a list of local branch names."""
    stdout, _, _ = run_command(["git", "branch"])
    branches = []
    for line in stdout.split("\n"):
        line = line.strip()
        if line:
            if line.startswith("* "):
                line = line[2:]
            branches.append(line)
    return branches


def create_and_switch_branch(name: str) -> Tuple[bool, str]:
    """Creates and checks out a new branch. Returns (success, error_msg)."""
    _, stderr, code = run_command(["git", "checkout", "-b", name], check=False)
    if code == 0:
        return True, ""
    return False, stderr


def switch_to_branch(name: str) -> Tuple[bool, str]:
    """Checks out an existing branch. Returns (success, error_msg)."""
    _, stderr, code = run_command(["git", "checkout", name], check=False)
    if code == 0:
        return True, ""
    return False, stderr


def move_changes_to_feature_branch(new_branch: str, default_branch: str) -> bool:
    """Move committed/uncommitted changes from default_branch to new_branch, resetting to origin."""
    print(
        colorize(
            f"Moving changes to feature branch '{new_branch}'...", Colors.OKBLUE
        )
    )

    # 1. Check if there are uncommitted changes to stash
    has_uncommitted = len(get_git_status()) > 0
    stashed = False
    if has_uncommitted:
        print("Stashing uncommitted changes...")
        run_command(["git", "stash"])
        stashed = True

    # 2. Create the new branch at current HEAD (preserves any local commits)
    _, err, code = run_command(["git", "branch", new_branch], check=False)
    if code != 0:
        print(colorize(f"Error creating branch '{new_branch}': {err}", Colors.FAIL))
        if stashed:
            run_command(["git", "stash", "pop"])
        return False

    # 3. Reset default branch to origin/default_branch (to remove local commits from default branch)
    remote_branch = f"origin/{default_branch}"
    if check_remote_exists("origin"):
        _, _, rc = run_command(
            ["git", "rev-parse", "--verify", remote_branch], check=False
        )
        if rc == 0:
            print(
                colorize(
                    f"Resetting '{default_branch}' back to '{remote_branch}'...",
                    Colors.OKBLUE,
                )
            )
            run_command(["git", "reset", "--hard", remote_branch])
        else:
            print(
                colorize(
                    f"Remote branch '{remote_branch}' not found. Cannot reset local "
                    f"'{default_branch}' to origin. Keeping commits on both branches.",
                    Colors.WARNING,
                )
            )

    # 4. Checkout the new branch
    _, err, code = run_command(["git", "checkout", new_branch], check=False)
    if code != 0:
        print(colorize(f"Error checking out branch '{new_branch}': {err}", Colors.FAIL))
        return False

    # 5. Pop the stash
    if stashed:
        print("Restoring uncommitted changes...")
        run_command(["git", "stash", "pop"])

    print(
        colorize(
            f"Successfully moved changes to branch '{new_branch}'!", Colors.OKGREEN
        )
    )
    return True


def handle_branch_switching(target_branch: str, yes_flag: bool) -> bool:
    """Attempts to switch to target_branch, creating it if it doesn't exist."""
    current = get_current_branch()
    if current == target_branch and not is_detached_head():
        print(f"Already on branch: {colorize(target_branch, Colors.BOLD)}")
        return True

    print(colorize(f"Switching to branch '{target_branch}'...", Colors.OKBLUE))
    stdout, stderr, code = run_command(["git", "checkout", target_branch], check=False)

    if code == 0:
        print(
            colorize(
                f"Successfully switched to branch '{target_branch}'", Colors.OKGREEN
            )
        )
        return True

    # If checkout failed, it might not exist. Ask to create it.
    create_branch = False
    if yes_flag or not sys.stdin.isatty():
        create_branch = True
    else:
        try:
            choice = (
                input(
                    colorize(
                        f"Branch '{target_branch}' does not exist. "
                        "Create a new branch with this name? [Y/n]: ",
                        Colors.BOLD,
                    )
                )
                .strip()
                .lower()
            )
            create_branch = choice not in ["n", "no"]
        except KeyboardInterrupt:
            print(colorize("\nBranch switch cancelled.", Colors.WARNING))
            return False

    if create_branch:
        _, stderr, code = run_command(["git", "checkout", "-b", target_branch], check=False)
        if code == 0:
            print(
                colorize(
                    f"Successfully created and switched to new branch '{target_branch}'",
                    Colors.OKGREEN,
                )
            )
            return True
        else:
            print(colorize(f"Error creating branch '{target_branch}': {stderr}", Colors.FAIL))
            return False
    return False


def resolve_detached_head(yes_flag: bool) -> Optional[str]:
    """Handles Git checkout / branch creation when HEAD is detached."""
    print(
        colorize(
            "\n⚠️  Warning: You are in a 'detached HEAD' state (not on any active branch).",
            Colors.WARNING,
        )
    )

    if yes_flag or not sys.stdin.isatty():
        temp_branch = f"auto-branch-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        print(
            colorize(
                f"Auto-creating and switching to temporary branch: '{temp_branch}'",
                Colors.OKBLUE,
            )
        )
        run_command(["git", "checkout", "-b", temp_branch])
        return temp_branch

    print("How would you like to proceed?")
    print("  1. Create and switch to a NEW branch")
    print("  2. Switch to an EXISTING branch")
    print("  3. Stay on detached HEAD (commits are local-only; pushes will require manual spec)")
    print("  4. Cancel operation")

    try:
        choice = input(colorize("Enter choice [1-4]: ", Colors.BOLD)).strip()
        if choice == "1":
            new_branch = input(colorize("Enter new branch name: ", Colors.BOLD)).strip()
            if new_branch:
                _, stderr, code = run_command(["git", "checkout", "-b", new_branch], check=False)
                if code == 0:
                    msg = f"Created and switched to branch '{new_branch}'"
                    print(colorize(msg, Colors.OKGREEN))
                    return new_branch
                print(colorize(f"Error creating branch: {stderr}", Colors.FAIL))
        elif choice == "2":
            stdout, _, _ = run_command(["git", "branch"])
            print("\nLocal branches:\n" + stdout)
            ext_branch = input(colorize("Enter existing branch name: ", Colors.BOLD)).strip()
            if ext_branch:
                stdout, stderr, code = run_command(["git", "checkout", ext_branch], check=False)
                if code == 0:
                    print(colorize(f"Switched to branch '{ext_branch}'", Colors.OKGREEN))
                    return ext_branch
                print(colorize(f"Error switching branch: {stderr}", Colors.FAIL))
        elif choice == "3":
            print(colorize("Proceeding in detached HEAD state...", Colors.WARNING))
            return None
        else:
            print(colorize("Operation cancelled.", Colors.WARNING))
            sys.exit(0)
    except KeyboardInterrupt:
        print(colorize("\nOperation cancelled by user.", Colors.WARNING))
        sys.exit(0)

    return None
