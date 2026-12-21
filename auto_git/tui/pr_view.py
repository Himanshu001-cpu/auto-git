"""TUI view for Pull Request creation."""

from auto_git.tui._curses import curses
import webbrowser

from auto_git.tui.core import (
    PAIR_ERROR, PAIR_INFO, PAIR_NORMAL, PAIR_OK, PAIR_WARNING,
    draw_box, draw_separator, safe_addstr, wait_for_key,
)
from auto_git.tui.menu import Menu
from auto_git.git_ops import get_current_branch, get_default_branch, is_detached_head
from auto_git.pull_request import build_pr_compare_url, create_pr_via_gh
from auto_git.remote import check_remote_exists, is_gh_cli_authenticated


def show_pr(win):
    """Pull Request creation screen."""
    win.erase()
    max_h, max_w = win.getmaxyx()
    box_w = min(max_w - 2, 70)
    box_x = max(0, (max_w - box_w) // 2)
    box_h = max_h - 2

    draw_box(win, 0, box_x, box_h, box_w, " Pull Request ")

    if not check_remote_exists("origin"):
        safe_addstr(win, 3, box_x + 4, "No remote 'origin' configured.",
                    curses.color_pair(PAIR_WARNING))
        wait_for_key(win)
        return

    if is_detached_head():
        safe_addstr(win, 3, box_x + 4, "Cannot create PR: HEAD is detached.",
                    curses.color_pair(PAIR_WARNING))
        wait_for_key(win)
        return

    source = get_current_branch()
    target = get_default_branch()

    if source == target:
        safe_addstr(win, 3, box_x + 4,
                    f"Cannot create PR: already on default branch '{target}'.",
                    curses.color_pair(PAIR_WARNING))
        wait_for_key(win)
        return

    safe_addstr(win, 2, box_x + 4, f"Source: {source}",
                curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
    safe_addstr(win, 3, box_x + 4, f"Target: {target}",
                curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)

    # Build method options
    methods = []
    gh_available = is_gh_cli_authenticated()
    if gh_available:
        methods.append("GitHub CLI (gh)")
    methods.append("Browser link")

    safe_addstr(win, 5, box_x + 4, "Method:",
                curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)

    menu = Menu(methods)
    menu_y = 7

    while True:
        for row in range(menu_y, menu_y + 4):
            safe_addstr(win, row, box_x + 1, " " * (box_w - 2))
        menu.render(win, menu_y, box_x + 2, 4, box_w - 4)
        draw_separator(win, box_h - 2, box_x, box_w)
        safe_addstr(win, box_h - 1, box_x + 2, "  Enter: Create   Esc: Cancel",
                    curses.color_pair(PAIR_INFO))
        win.refresh()

        key = win.getch()
        if key == 27:
            return
        if key == curses.KEY_RESIZE:
            return

        selected = menu.handle_key(key, 4)
        if selected is None:
            continue

        if selected == "GitHub CLI (gh)":
            safe_addstr(win, 11, box_x + 4, "Creating PR via gh CLI...",
                        curses.color_pair(PAIR_INFO))
            win.refresh()
            success, msg = create_pr_via_gh(source, target)
            if success:
                safe_addstr(win, 12, box_x + 4, f"PR created: {msg}"[:box_w-8],
                            curses.color_pair(PAIR_OK) | curses.A_BOLD)
            else:
                safe_addstr(win, 12, box_x + 4, f"Error: {msg}"[:box_w-8],
                            curses.color_pair(PAIR_ERROR))
        else:
            url = build_pr_compare_url(source, target)
            if url:
                safe_addstr(win, 11, box_x + 4, "Compare URL:",
                            curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
                safe_addstr(win, 12, box_x + 4, url[:box_w-8],
                            curses.color_pair(PAIR_INFO))
                try:
                    webbrowser.open(url)
                    safe_addstr(win, 13, box_x + 4, "Opened in browser.",
                                curses.color_pair(PAIR_OK))
                except Exception:
                    safe_addstr(win, 13, box_x + 4, "Copy the URL above to your browser.",
                                curses.color_pair(PAIR_WARNING))
            else:
                safe_addstr(win, 11, box_x + 4, "Could not determine remote URL.",
                            curses.color_pair(PAIR_ERROR))

        wait_for_key(win)
        return
