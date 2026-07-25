"""Git commit history display and interactive rollback utility."""

from typing import Dict, List, Optional, Tuple

from auto_git.colors import Colors, colorize
from auto_git.git_ops import get_current_branch, is_detached_head
from auto_git.remote import check_remote_exists
from auto_git.utils import run_command


def fetch_commit_history(count: int = 15) -> Dict[str, object]:
    """Fetches local and remote commit history without printing.

    Returns a dict with keys:
        "local": list of dicts with "hash", "date", "author", "msg"
        "remote": list of dicts (same structure)
        "branch": current branch name or None
    """
    remote_exists = check_remote_exists("origin")
    if remote_exists:
        run_command(["git", "fetch", "origin"], check=False)

    local_log, _, _ = run_command(
        ["git", "log", "--oneline", "-n", str(count), "--date=short",
         "--format=%h | %cd | %an | %s"],
        check=False,
    )

    local_commits: List[Dict[str, str]] = []
    if local_log:
        for line in local_log.split("\n"):
            if line.strip():
                parts = line.split("|")
                if len(parts) >= 4:
                    local_commits.append({
                        "hash": parts[0].strip(),
                        "date": parts[1].strip(),
                        "author": parts[2].strip(),
                        "msg": parts[3].strip(),
                    })

    current_branch = get_current_branch() if not is_detached_head() else None
    remote_commits: List[Dict[str, str]] = []
    if remote_exists and current_branch:
        remote_log, _, _ = run_command(
            ["git", "log", f"origin/{current_branch}", "--oneline", "-n",
             str(count), "--date=short", "--format=%h | %cd | %an | %s"],
            check=False,
        )
        if remote_log:
            for line in remote_log.split("\n"):
                if line.strip():
                    parts = line.split("|")
                    if len(parts) >= 4:
                        remote_commits.append({
                            "hash": parts[0].strip(),
                            "date": parts[1].strip(),
                            "author": parts[2].strip(),
                            "msg": parts[3].strip(),
                        })

    return {
        "local": local_commits,
        "remote": remote_commits,
        "branch": current_branch,
    }


def validate_rollback_target(
    choice: str, local_hashes: List[str]
) -> Tuple[Optional[str], Optional[str]]:
    """Resolves a user choice (1-based index or commit hash) to a validated commit.

    Returns (commit_hash, error_message). On success error_message is None;
    on failure commit_hash is None.
    """
    if choice.isdigit():
        idx = int(choice) - 1
        if 0 <= idx < len(local_hashes):
            return local_hashes[idx], None
        return None, "Invalid index number."

    stdout, _, code = run_command(["git", "cat-file", "-t", choice], check=False)
    if code == 0 and stdout.strip() == "commit":
        return choice, None
    return None, f"Error: '{choice}' is not a valid commit hash in this repository."


def execute_rollback(target_commit: str, mode: str) -> Tuple[bool, str]:
    """Performs git reset with the given mode.

    Args:
        target_commit: The commit hash to reset to.
        mode: One of "--soft", "--mixed", "--hard".

    Returns (success, message).
    """
    _, stderr, code = run_command(["git", "reset", mode, target_commit], check=False)
    if code == 0:
        return True, f"Successfully rolled back to commit {target_commit}!"
    return False, f"Error executing rollback: {stderr}"


def show_history_and_rollback() -> None:
    """Fetches remote updates, displays local and remote git logs, and provides rollback menu."""
    print(colorize("\n--- Git Commit History & Rollback Utility ---", Colors.HEADER))

    remote_exists = check_remote_exists("origin")
    if remote_exists:
        print(
            colorize(
                "Fetching latest changes from remote (git fetch origin)...", Colors.OKBLUE
            )
        )

    history = fetch_commit_history()
    local_hashes = [c["hash"] for c in history["local"]]
    current_branch = history["branch"]

    # Display Local Log
    print(colorize("\n--- Recent Local Commits ---", Colors.OKCYAN))
    if history["local"]:
        for idx, commit in enumerate(history["local"]):
            print(
                f"  [{idx + 1}] {colorize(commit['hash'], Colors.BOLD)} - "
                f"{commit['date']} ({commit['author']}): {commit['msg']}"
            )
    else:
        print("  No commits found.")

    # Display Remote Log
    if remote_exists and current_branch and history["remote"]:
        print(
            colorize(
                f"\n--- Recent Remote Commits (origin/{current_branch}) ---", Colors.OKCYAN
            )
        )
        for commit in history["remote"]:
            print(
                f"  {colorize(commit['hash'], Colors.BOLD)} - "
                f"{commit['date']} ({commit['author']}): {commit['msg']}"
            )
    elif remote_exists and current_branch:
        print(
            colorize(
                f"\n--- Recent Remote Commits (origin/{current_branch}) ---", Colors.OKCYAN
            )
        )
        print("  No matching remote branch found or no remote commits.")

    # Ask for commit to rollback to
    print(colorize("\nRollback Options:", Colors.BOLD))
    print("Select a commit to roll back to. You can enter:")
    print("  - The number corresponding to the local commit (e.g. 1, 2, 3)")
    print("  - Any full or abbreviated commit hash (local or remote)")
    print("  - 'cancel' to exit")

    try:
        choice = input(colorize("Enter your choice: ", Colors.BOLD)).strip()
        if not choice or choice.lower() == "cancel":
            print(colorize("Rollback cancelled.", Colors.WARNING))
            return

        target_commit, error = validate_rollback_target(choice, local_hashes)
        if error:
            print(colorize(error, Colors.FAIL))
            return

        # Ask for rollback type
        print(colorize(f"\nConfirm rollback to commit {target_commit}:", Colors.WARNING))
        print("Select the type of rollback:")
        print(
            f"  {colorize('1. Soft', Colors.OKGREEN)}  - Reset HEAD to commit. "
            "Keep all changes staged in your index."
        )
        print(
            f"  {colorize('2. Mixed', Colors.OKBLUE)} - Reset HEAD and index. "
            "Keep changes unstaged in your working directory."
        )
        print(
            f"  {colorize('3. Hard', Colors.FAIL)}  - Reset HEAD, index, and working directory. "
            f"{colorize('ALL UNCOMMITTED CHANGES WILL BE LOST!', Colors.BOLD)}"
        )
        print("  4. Cancel")

        type_choice = input(colorize("Enter type [1-4]: ", Colors.BOLD)).strip()
        if type_choice == "1":
            mode = "--soft"
        elif type_choice == "2":
            mode = "--mixed"
        elif type_choice == "3":
            confirm = (
                input(
                    colorize(
                        "⚠️ WARNING: This will delete all uncommitted changes. "
                        "Type 'YES' to confirm: ",
                        Colors.FAIL,
                    )
                )
                .strip()
                .upper()
            )
            if confirm in ["YES", "Y"]:
                mode = "--hard"
            else:
                print(
                    colorize(
                        "Rollback cancelled (failed to confirm hard reset).",
                        Colors.WARNING,
                    )
                )
                return
        else:
            print(colorize("Rollback cancelled.", Colors.WARNING))
            return

        print(colorize(f"Performing git reset {mode} {target_commit}...", Colors.OKBLUE))
        success, message = execute_rollback(target_commit, mode)
        if success:
            print(colorize(message, Colors.OKGREEN))
        else:
            print(colorize(message, Colors.FAIL))

    except KeyboardInterrupt:
        print(colorize("\nRollback cancelled.", Colors.WARNING))
