"""Main Command Line Interface for Auto Git."""

import argparse
import os
import sys

from auto_git import __version__
from auto_git.branch import (
    handle_branch_switching,
    move_changes_to_feature_branch,
    resolve_detached_head,
)
from auto_git.colors import Colors, colorize
from auto_git.git_ops import (
    check_merge_conflicts,
    generate_auto_commit_message,
    get_current_branch,
    get_default_branch,
    get_git_status,
    is_detached_head,
    print_status_summary,
)
from auto_git.pull_request import create_pull_request
from auto_git.remote import (
    authenticate_gh_cli,
    check_remote_exists,
    get_available_repo_name,
    get_github_username,
    is_gh_cli_authenticated,
)
from auto_git.rollback import show_history_and_rollback
from auto_git.utils import run_command


def main() -> None:
    """Main CLI entry point for auto_git."""
    parser = argparse.ArgumentParser(
        description="Automate git add, commit, and push to GitHub."
    )
    parser.add_argument(
        "-v", "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "-b",
        "--branch",
        help="Switch or create a branch. If it doesn't exist, you will be prompted to create it.",
    )
    parser.add_argument(
        "-m",
        "--message",
        help=(
            "Commit message. If omitted, you will be prompted or "
            "an automated one will be generated."
        ),
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help=(
            "Skip prompts and run completely automatically "
            "(auto-generate commit message, auto-push)."
        ),
    )
    parser.add_argument(
        "--no-push",
        action="store_true",
        help="Commit changes locally but do not push to GitHub.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the steps that would be taken without executing them.",
    )
    parser.add_argument(
        "-r",
        "--rollback",
        action="store_true",
        help="Display commit history and roll back to a previous commit.",
    )
    parser.add_argument(
        "-p",
        "--pull-request",
        action="store_true",
        help=(
            "Create a Pull Request to merge your changes into the default branch "
            "(e.g. main/master) after pushing."
        ),
    )
    parser.add_argument(
        "--tui",
        action="store_true",
        help="Launch the interactive Terminal User Interface (Linux/macOS).",
    )

    args = parser.parse_args()

    # TUI early exit — launch TUI and return immediately
    if args.tui:
        from auto_git.tui import launch
        launch()
        return

    # 1. Ensure we are in a Git repository; initialize if not
    _, err, code = run_command(["git", "rev-parse", "--is-inside-work-tree"], check=False)
    if code != 0:
        print(colorize("This directory is not a Git repository.", Colors.WARNING))

        init_repo = False
        if args.yes or not sys.stdin.isatty():
            init_repo = True
        else:
            try:
                user_choice = (
                    input(
                        colorize(
                            "Would you like to initialize a new Git repository here? [Y/n]: ",
                            Colors.BOLD,
                        )
                    )
                    .strip()
                    .lower()
                )
                init_repo = user_choice not in ["n", "no"]
            except KeyboardInterrupt:
                print(colorize("\nOperation cancelled.", Colors.WARNING))
                sys.exit(0)

        if init_repo:
            print(colorize("Initializing Git repository...", Colors.OKBLUE))
            _, init_err, init_code = run_command(["git", "init"])
            if init_code != 0:
                print(
                    colorize(
                        f"Error initializing Git repository: {init_err}", Colors.FAIL
                    )
                )
                sys.exit(1)
            print(colorize("Git repository initialized successfully!", Colors.OKGREEN))

            default_branch = "main"
            if not args.yes and sys.stdin.isatty():
                try:
                    user_branch = input(
                        colorize(
                            f"Enter branch name [Default: '{default_branch}']: ", Colors.BOLD
                        )
                    ).strip()
                    if user_branch:
                        default_branch = user_branch
                except KeyboardInterrupt:
                    print(colorize("\nOperation cancelled.", Colors.WARNING))
                    sys.exit(0)

            run_command(["git", "checkout", "-b", default_branch], check=False)
            run_command(["git", "branch", "-M", default_branch], check=False)
            print(f"Created and switched to branch: {colorize(default_branch, Colors.BOLD)}")

            configure_remote = False
            if args.yes or not sys.stdin.isatty():
                configure_remote = True
            else:
                try:
                    user_choice = (
                        input(
                            colorize(
                                "Would you like to configure a remote GitHub repository URL? "
                                "[Y/n]: ",
                                Colors.BOLD,
                            )
                        )
                        .strip()
                        .lower()
                    )
                    configure_remote = user_choice not in ["n", "no"]
                except KeyboardInterrupt:
                    print(colorize("\nOperation cancelled.", Colors.WARNING))
                    sys.exit(0)

            if configure_remote:
                remote_url = None
                if not args.yes and sys.stdin.isatty():
                    try:
                        remote_url = input(
                            colorize(
                                "Enter remote GitHub repository URL "
                                "(e.g. https://github.com/user/repo.git) "
                                "[Press Enter to auto-create/suggest]: ",
                                Colors.BOLD,
                            )
                        ).strip()
                    except KeyboardInterrupt:
                        print(colorize("\nOperation cancelled.", Colors.WARNING))
                        sys.exit(0)

                if not remote_url:
                    base_name = os.path.basename(os.getcwd())
                    username = get_github_username()
                    gh_auth = is_gh_cli_authenticated()

                    if not gh_auth:
                        _, _, code = run_command(["gh", "--version"], check=False)
                        gh_installed = code != 127

                        if gh_installed:
                            do_auth = False
                            if args.yes or not sys.stdin.isatty():
                                do_auth = True
                            else:
                                try:
                                    auth_choice = (
                                        input(
                                            colorize(
                                                "GitHub CLI (gh) is not authenticated. "
                                                "Would you like to log in now? [Y/n]: ",
                                                Colors.BOLD,
                                            )
                                        )
                                        .strip()
                                        .lower()
                                    )
                                    do_auth = auth_choice not in ["n", "no"]
                                except KeyboardInterrupt:
                                    print(colorize("\nOperation cancelled.", Colors.WARNING))
                                    sys.exit(0)

                            if do_auth:
                                if authenticate_gh_cli():
                                    gh_auth = is_gh_cli_authenticated()
                                    username = get_github_username()

                    if gh_auth:
                        available_name = get_available_repo_name(username, base_name)
                        create_repo = False

                        if args.yes or not sys.stdin.isatty():
                            create_repo = True
                        else:
                            try:
                                choice = (
                                    input(
                                        colorize(
                                            f"GitHub repository '{username}/{available_name}' "
                                            "is available. Create it automatically on GitHub? "
                                            "[Y/n]: ",
                                            Colors.BOLD,
                                        )
                                    )
                                    .strip()
                                    .lower()
                                )
                                create_repo = choice not in ["n", "no"]
                            except KeyboardInterrupt:
                                print(colorize("\nOperation cancelled.", Colors.WARNING))
                                sys.exit(0)

                        if create_repo:
                            is_public = True
                            if not args.yes and sys.stdin.isatty():
                                try:
                                    vis_choice = (
                                        input(
                                            colorize(
                                                "Make the repository public? [Y/n]: ",
                                                Colors.BOLD,
                                            )
                                        )
                                        .strip()
                                        .lower()
                                    )
                                    is_public = vis_choice not in ["n", "no"]
                                except KeyboardInterrupt:
                                    print(
                                        colorize("\nOperation cancelled.", Colors.WARNING)
                                    )
                                    sys.exit(0)

                            visibility = "--public" if is_public else "--private"
                            print(
                                colorize(
                                    f"Creating GitHub repository '{available_name}' "
                                    f"({visibility})...",
                                    Colors.OKBLUE,
                                )
                            )
                            stdout, stderr, code = run_command(
                                [
                                    "gh",
                                    "repo",
                                    "create",
                                    available_name,
                                    visibility,
                                    "--source=.",
                                    "--remote=origin",
                                ],
                                check=False,
                            )
                            if code == 0:
                                stdout_url, _, _ = run_command(
                                    ["git", "remote", "get-url", "origin"], check=False
                                )
                                remote_url = (
                                    stdout_url.strip()
                                    if stdout_url
                                    else f"https://github.com/{username}/{available_name}.git"
                                )
                                print(
                                    colorize(
                                        f"Successfully created and linked repository: {remote_url}",
                                        Colors.OKGREEN,
                                    )
                                )
                            else:
                                print(
                                    colorize(
                                        f"Error creating repository via GitHub CLI: {stderr}",
                                        Colors.WARNING,
                                    )
                                )
                                remote_url = (
                                    f"https://github.com/{username}/{available_name}.git"
                                )
                        else:
                            remote_url = (
                                f"https://github.com/{username}/{available_name}.git"
                            )
                    else:
                        remote_url = f"https://github.com/{username}/{base_name}.git"
                        if not args.yes:
                            print(
                                colorize(
                                    "Warning: GitHub CLI (gh) is not authenticated "
                                    "or not installed. Setting remote 'origin' "
                                    f"to default: {remote_url}",
                                    Colors.WARNING,
                                )
                            )
                            print(
                                colorize(
                                    "You will need to manually create this repository on "
                                    "GitHub.com first.",
                                    Colors.WARNING,
                                )
                            )

                if remote_url:
                    if check_remote_exists("origin"):
                        run_command(["git", "remote", "remove", "origin"], check=False)
                    _, remote_err, remote_code = run_command(
                        ["git", "remote", "add", "origin", remote_url], check=False
                    )
                    if remote_code != 0:
                        print(colorize(f"Error adding remote: {remote_err}", Colors.FAIL))
                    else:
                        print(
                            colorize(
                                f"Remote 'origin' set to: {remote_url}", Colors.OKGREEN
                            )
                        )
            else:
                print(colorize("Skipped remote URL configuration.", Colors.WARNING))
        else:
            print(colorize("Exiting.", Colors.FAIL))
            sys.exit(0)

    # 2. Rollback Feature trigger
    if args.rollback:
        show_history_and_rollback()
        return

    # 3. Check for detached HEAD
    current_branch = get_current_branch()
    if is_detached_head():
        resolved_branch = resolve_detached_head(args.yes)
        if resolved_branch:
            current_branch = resolved_branch

    # 4. Branch Switching/Creation Logic
    if args.branch:
        handle_branch_switching(args.branch, args.yes)
        current_branch = get_current_branch()
    elif not args.branch and not args.yes and sys.stdin.isatty() and not is_detached_head():
        try:
            target = input(
                colorize(
                    f"Current branch: '{current_branch}'. Enter a branch name to "
                    "switch/create (or press Enter to keep current): ",
                    Colors.BOLD,
                )
            ).strip()
            if target:
                handle_branch_switching(target, args.yes)
                current_branch = get_current_branch()
        except KeyboardInterrupt:
            print(colorize("\nBranch selection skipped.", Colors.WARNING))

    # 4.5. Default Branch Protection warning
    default_branch = get_default_branch()
    if current_branch == default_branch and not is_detached_head():
        has_uncommitted = len(get_git_status()) > 0
        has_unpushed = False
        if check_remote_exists("origin"):
            stdout_unpushed, _, _ = run_command(
                ["git", "log", f"origin/{default_branch}..HEAD", "--oneline"], check=False
            )
            if stdout_unpushed.strip():
                has_unpushed = True

        if (has_uncommitted or has_unpushed) and not args.yes and sys.stdin.isatty():
            print(
                colorize(
                    f"\n⚠️  Warning: You are currently on the default branch ('{default_branch}').",
                    Colors.WARNING,
                )
            )
            print(
                colorize(
                    "Pushing untested code directly to the default branch is not recommended.",
                    Colors.WARNING,
                )
            )
            try:
                move_feature = (
                    input(
                        colorize(
                            "Would you like to move your changes to a new feature branch "
                            "and create a Pull Request? [Y/n]: ",
                            Colors.BOLD,
                        )
                    )
                    .strip()
                    .lower()
                )
                if move_feature not in ["n", "no"]:
                    new_feature_branch = input(
                        colorize("Enter name for new feature branch: ", Colors.BOLD)
                    ).strip()
                    if new_feature_branch:
                        if move_changes_to_feature_branch(
                            new_feature_branch, default_branch
                        ):
                            current_branch = new_feature_branch
                            args.pull_request = True
            except KeyboardInterrupt:
                print(
                    colorize(
                        "\nFeature branch redirection skipped. Proceeding on default branch.",
                        Colors.WARNING,
                    )
                )

    # 5. Check for changes
    changes = get_git_status()
    if not changes:
        if args.pull_request:
            default_branch = get_default_branch()
            if current_branch != default_branch:
                create_pull_request(current_branch, default_branch)
                return
        print(colorize("Everything is up-to-date! No changes detected.", Colors.OKGREEN))
        return

    # 5.5 Check for merge conflicts
    conflicts = check_merge_conflicts(changes)
    if conflicts:
        print(
            colorize(
                "\n⚠️  Merge conflicts detected in the following files:", Colors.FAIL
            )
        )
        for conflict_file in conflicts:
            print(f"  {colorize('Conflict:', Colors.FAIL)} {conflict_file}")
        print(
            colorize(
                "\nPlease resolve all merge conflicts manually before committing.",
                Colors.WARNING,
            )
        )
        sys.exit(1)

    # 6. Print status summary
    print_status_summary(changes)

    if args.dry_run:
        print(colorize("\n[Dry Run] Actions that would be performed:", Colors.WARNING))
        print("  1. Run: git add -A")
        default_msg = generate_auto_commit_message(changes)
        commit_msg = args.message if args.message else default_msg
        print(f'  2. Run: git commit -m "{commit_msg}"')

        if not args.no_push:
            if check_remote_exists("origin"):
                if is_detached_head():
                    print(
                        "  3. Run: git push origin HEAD:<remote_branch> "
                        "(will prompt for remote branch name)"
                    )
                else:
                    print(f"  3. Run: git push origin {current_branch}")
            else:
                print("  3. [Skipped] No remote 'origin' configured to push to.")
        else:
            print("  3. [Skipped] No push requested (--no-push)")

        if args.pull_request:
            target = get_default_branch()
            if current_branch == target:
                print(
                    "  4. [Skipped] Cannot create Pull Request: already on default branch."
                )
            else:
                print(
                    f"  4. Run: Create GitHub Pull Request from '{current_branch}' to "
                    f"'{target}' (via gh CLI or browser compare link)"
                )
        print()
        return

    # 7. Git Add
    print(colorize("Staging changes (git add -A)...", Colors.OKBLUE))
    _, stderr, code = run_command(["git", "add", "-A"])
    if code != 0:
        print(colorize(f"Error staging files: {stderr}", Colors.FAIL))
        sys.exit(1)

    # 8. Determine Commit Message
    commit_msg = args.message
    if not commit_msg:
        if args.yes or not sys.stdin.isatty():
            commit_msg = generate_auto_commit_message(changes)
        else:
            try:
                default_suggestion = f"Update {len(changes)} files"
                user_input = input(
                    colorize(
                        f"Enter commit message [Default: '{default_suggestion}']: ",
                        Colors.BOLD,
                    )
                ).strip()
                commit_msg = user_input if user_input else default_suggestion
            except KeyboardInterrupt:
                print(
                    colorize(
                        "\nOperation cancelled by user. Resetting staged changes...",
                        Colors.WARNING,
                    )
                )
                run_command(["git", "reset"])
                sys.exit(0)

    # 9. Git Commit
    print(colorize(f"Committing changes: '{commit_msg}'", Colors.OKBLUE))
    _, stderr, code = run_command(["git", "commit", "-m", commit_msg])
    if code != 0:
        print(colorize(f"Error committing: {stderr}", Colors.FAIL))
        sys.exit(1)
    print(colorize("Changes successfully committed locally!", Colors.OKGREEN))

    # 10. Git Push
    if not args.no_push:
        if check_remote_exists("origin"):
            push_target = current_branch
            if is_detached_head():
                print(
                    colorize(
                        "\n⚠️ You are pushing from a detached HEAD state.", Colors.WARNING
                    )
                )
                if args.yes or not sys.stdin.isatty():
                    print(
                        colorize(
                            "Auto-skipping push in detached HEAD autopilot mode. "
                            "Run git checkout <branch> to push changes.",
                            Colors.WARNING,
                        )
                    )
                    return
                else:
                    try:
                        dest_branch = input(
                            colorize(
                                "Enter the remote branch name to push these commits to "
                                "(e.g. main, dev): ",
                                Colors.BOLD,
                            )
                        ).strip()
                        if not dest_branch:
                            print(
                                colorize(
                                    "No remote branch specified. Skipping push.",
                                    Colors.WARNING,
                                )
                            )
                            return
                        push_target = f"HEAD:{dest_branch}"
                    except KeyboardInterrupt:
                        print(colorize("\nPush skipped.", Colors.WARNING))
                        return

            print(
                colorize(
                    f"Pushing changes to remote (origin {push_target})...", Colors.OKBLUE
                )
            )
            _, stderr, code = run_command(["git", "push", "origin", push_target])
            if code != 0:
                print(colorize(f"\nError pushing to GitHub: {stderr}", Colors.FAIL))
                print(
                    colorize(
                        "Tip: Ensure you have internet access and write permissions, "
                        "or run 'git pull' if the remote branch contains updates.",
                        Colors.WARNING,
                    )
                )
                sys.exit(1)
            print(colorize("Successfully pushed to GitHub!", Colors.OKGREEN))
        else:
            print(
                colorize(
                    "No remote named 'origin' configured. Skipping push.", Colors.WARNING
                )
            )
            print(
                colorize(
                    "Tip: You can add one using: git remote add origin <github-repo-url>",
                    Colors.OKCYAN,
                )
            )
    else:
        print(colorize("Skipping push to remote (--no-push).", Colors.WARNING))

    # 11. Create Pull Request
    if not args.no_push:
        default_branch = get_default_branch()
        if current_branch != default_branch:
            if not args.pull_request and not args.yes and sys.stdin.isatty():
                try:
                    create_pr = (
                        input(
                            colorize(
                                f"\nWould you like to create a Pull Request to merge "
                                f"'{current_branch}' into GitHub? [Y/n]: ",
                                Colors.BOLD,
                            )
                        )
                        .strip()
                        .lower()
                    )
                    if create_pr not in ["n", "no"]:
                        args.pull_request = True
                except KeyboardInterrupt:
                    print(
                        colorize("\nPull Request prompt cancelled.", Colors.WARNING)
                    )

            if args.pull_request:
                create_pull_request(current_branch, default_branch)
        elif args.pull_request:
            print(
                colorize(
                    f"\nCannot create Pull Request: The current branch '{current_branch}' "
                    "is already the default/target branch.",
                    Colors.WARNING,
                )
            )
    elif args.pull_request:
        print(
            colorize(
                "\n[Skipped Pull Request] Cannot create Pull Request when --no-push is enabled.",
                Colors.WARNING,
            )
        )


if __name__ == "__main__":
    main()
