"""Auto Git Package."""

__version__ = "0.1.1"

from auto_git.colors import Colors, colorize
from auto_git.utils import run_command
from auto_git.remote import (
    check_remote_exists,
    get_github_repo_url,
    is_gh_cli_authenticated,
    authenticate_gh_cli,
    get_github_username,
    is_repo_name_available,
    get_available_repo_name,
)
from auto_git.git_ops import (
    CONFLICT_STATUSES,
    is_merge_conflict_status,
    parse_porcelain_z,
    get_git_status,
    check_merge_conflicts,
    get_current_branch,
    is_detached_head,
    get_default_branch,
    print_status_summary,
    generate_auto_commit_message,
)
from auto_git.branch import (
    list_local_branches,
    create_and_switch_branch,
    switch_to_branch,
    move_changes_to_feature_branch,
    handle_branch_switching,
    resolve_detached_head,
)
from auto_git.pull_request import build_pr_compare_url, create_pr_via_gh, create_pull_request
from auto_git.rollback import (
    fetch_commit_history,
    validate_rollback_target,
    execute_rollback,
    show_history_and_rollback,
)
from auto_git.cli import main

__all__ = [
    "__version__",
    "Colors",
    "colorize",
    "run_command",
    "check_remote_exists",
    "get_github_repo_url",
    "is_gh_cli_authenticated",
    "authenticate_gh_cli",
    "get_github_username",
    "is_repo_name_available",
    "get_available_repo_name",
    "CONFLICT_STATUSES",
    "is_merge_conflict_status",
    "parse_porcelain_z",
    "get_git_status",
    "check_merge_conflicts",
    "get_current_branch",
    "is_detached_head",
    "get_default_branch",
    "print_status_summary",
    "generate_auto_commit_message",
    "list_local_branches",
    "create_and_switch_branch",
    "switch_to_branch",
    "move_changes_to_feature_branch",
    "handle_branch_switching",
    "resolve_detached_head",
    "build_pr_compare_url",
    "create_pr_via_gh",
    "create_pull_request",
    "fetch_commit_history",
    "validate_rollback_target",
    "execute_rollback",
    "show_history_and_rollback",
    "main",
]
