"""Main TUI dashboard — repo info and action dispatch."""

from auto_git.tui._curses import curses
import os

from auto_git.tui.core import (
    PAIR_ERROR, PAIR_INFO, PAIR_NORMAL, PAIR_OK, PAIR_WARNING,
    draw_box, draw_separator, init_colors, safe_addstr, safe_curs_set, wait_for_key,
)
from auto_git.tui.menu import Menu
from auto_git.git_ops import (
    check_merge_conflicts,
    generate_auto_commit_message,
    get_current_branch,
    get_git_status,
    is_detached_head,
)
from auto_git.remote import check_remote_exists, get_github_repo_url
from auto_git.utils import run_command


ACTIONS = [
    "View Status",
    "Commit Changes",
    "Push to Remote",
    "Switch Branch",
    "Rollback",
    "Create Pull Request",
    "Quick Commit & Push",
    "Quit",
]


def _get_repo_info():
    """Gather repository state for the dashboard header."""
    cwd = os.getcwd()
    branch = get_current_branch() if not is_detached_head() else "(detached HEAD)"
    remote_url = get_github_repo_url() or "(none)"
    remote_ok = check_remote_exists("origin")
    changes = get_git_status()

    modified = sum(1 for s, _ in changes if "M" in s)
    added = sum(1 for s, _ in changes if "A" in s or "?" in s)
    deleted = sum(1 for s, _ in changes if "D" in s)
    conflicts = len(check_merge_conflicts(changes))

    status_parts = []
    if modified:
        status_parts.append(f"{modified} modified")
    if added:
        status_parts.append(f"{added} added")
    if deleted:
        status_parts.append(f"{deleted} deleted")
    if conflicts:
        status_parts.append(f"{conflicts} conflicts")
    status_text = ", ".join(status_parts) if status_parts else "clean"

    return {
        "cwd": cwd,
        "branch": branch,
        "remote_url": remote_url,
        "remote_ok": remote_ok,
        "status_text": status_text,
        "change_count": len(changes),
    }


def _draw_dashboard(win, info, menu):
    """Render the full dashboard screen."""
    win.erase()
    max_h, max_w = win.getmaxyx()
    box_w = min(max_w - 2, 70)
    box_x = max(0, (max_w - box_w) // 2)

    # Outer box
    box_h = max_h - 2
    draw_box(win, 0, box_x, box_h, box_w, " auto-git ")

    # Repo info — truncate long paths/URLs so they never overwrite the right box border
    max_val_w = max(1, box_w - 13)

    def _trunc_left(val):
        if len(val) <= max_val_w:
            return val
        return ("..." + val[-(max_val_w - 3):]) if max_val_w > 3 else val[:max_val_w]

    def _trunc_right(val):
        if len(val) <= max_val_w:
            return val
        return (val[:max_val_w - 3] + "...") if max_val_w > 3 else val[:max_val_w]

    row = 2
    safe_addstr(win, row, box_x + 3, "Repo:   ", curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
    safe_addstr(win, row, box_x + 11, _trunc_left(info["cwd"]), curses.color_pair(PAIR_NORMAL))
    row += 1
    safe_addstr(win, row, box_x + 3, "Branch: ", curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
    safe_addstr(win, row, box_x + 11, _trunc_right(info["branch"]), curses.color_pair(PAIR_OK))
    row += 1
    safe_addstr(win, row, box_x + 3, "Remote: ", curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
    remote_color = PAIR_OK if info["remote_ok"] else PAIR_WARNING
    safe_addstr(
        win, row, box_x + 11, _trunc_right(info["remote_url"]), curses.color_pair(remote_color)
    )
    row += 1
    safe_addstr(win, row, box_x + 3, "Status: ", curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
    status_color = PAIR_OK if info["change_count"] == 0 else PAIR_WARNING
    safe_addstr(
        win, row, box_x + 11, _trunc_right(info["status_text"]), curses.color_pair(status_color)
    )

    # Separator
    row += 2
    draw_separator(win, row, box_x, box_w)

    # Menu
    row += 2
    menu_height = min(len(ACTIONS) + 2, box_h - row - 4)
    menu.render(win, row, box_x + 2, menu_height, box_w - 4)

    # Footer separator + key hints
    footer_row = box_h - 2
    draw_separator(win, footer_row, box_x, box_w)
    hints = "  ↑/↓/j/k: Navigate   Enter: Select   q: Quit"
    safe_addstr(win, footer_row + 1, box_x + 2, hints, curses.color_pair(PAIR_INFO))

    win.refresh()


def _quick_commit_push(win, box_x):
    """Execute add → auto-commit → push inline on the dashboard."""
    max_h, max_w = win.getmaxyx()
    msg_y = max_h - 3

    def _status(text, color=PAIR_INFO):
        safe_addstr(win, msg_y, box_x + 3, " " * (max_w - box_x - 6))
        safe_addstr(win, msg_y, box_x + 3, text, curses.color_pair(color))
        win.refresh()

    changes = get_git_status()
    if not changes:
        _status("No changes to commit.", PAIR_OK)
        wait_for_key(win)
        return

    _status("Staging changes...")
    _, stderr, code = run_command(["git", "add", "-A"])
    if code != 0:
        _status(f"Stage error: {stderr}", PAIR_ERROR)
        wait_for_key(win)
        return

    commit_msg = generate_auto_commit_message(changes)
    _status(f"Committing: {commit_msg[:40]}...")
    _, stderr, code = run_command(["git", "commit", "-m", commit_msg])
    if code != 0:
        _status(f"Commit error: {stderr}", PAIR_ERROR)
        wait_for_key(win)
        return

    if check_remote_exists("origin"):
        branch = get_current_branch()
        _status(f"Pushing to origin/{branch}...")
        _, stderr, code = run_command(["git", "push", "origin", branch])
        if code != 0:
            _status(f"Push error: {stderr}", PAIR_ERROR)
            wait_for_key(win)
            return
        _status("Done! Changes committed and pushed.", PAIR_OK)
    else:
        _status("Done! Changes committed (no remote configured).", PAIR_OK)

    wait_for_key(win)


def run_tui(stdscr):
    """Main TUI loop — called via curses.wrapper()."""
    init_colors()
    safe_curs_set(0)
    stdscr.keypad(True)

    menu = Menu(ACTIONS)

    while True:
        info = _get_repo_info()
        _draw_dashboard(stdscr, info, menu)

        key = stdscr.getch()

        if key == curses.KEY_RESIZE:
            continue

        if key in (ord("q"), ord("Q")):
            break

        selected = menu.handle_key(key, len(ACTIONS))
        if selected is None:
            continue

        if selected == "Quit":
            break
        elif selected == "View Status":
            from auto_git.tui.status_view import show_status
            show_status(stdscr)
        elif selected == "Commit Changes":
            from auto_git.tui.commit_view import show_commit
            show_commit(stdscr)
        elif selected == "Push to Remote":
            from auto_git.tui.push_view import show_push
            show_push(stdscr)
        elif selected == "Switch Branch":
            from auto_git.tui.branch_view import show_branches
            show_branches(stdscr)
        elif selected == "Rollback":
            from auto_git.tui.rollback_view import show_rollback
            show_rollback(stdscr)
        elif selected == "Create Pull Request":
            from auto_git.tui.pr_view import show_pr
            show_pr(stdscr)
        elif selected == "Quick Commit & Push":
            max_w = stdscr.getmaxyx()[1]
            box_w = min(max_w - 2, 70)
            box_x = max(0, (max_w - box_w) // 2)
            _quick_commit_push(stdscr, box_x)
