"""TUI view for pushing commits to remote."""

from auto_git.tui._curses import curses

from auto_git.tui.core import (
    ENTER_KEYS, PAIR_ERROR, PAIR_INFO, PAIR_NORMAL, PAIR_OK, PAIR_WARNING,
    draw_box, draw_separator, safe_addstr, wait_for_key,
)
from auto_git.git_ops import get_current_branch, is_detached_head
from auto_git.remote import check_remote_exists
from auto_git.utils import run_command


def show_push(win):
    """Show unpushed commits and push to remote on confirmation."""
    while True:
        win.erase()
        max_h, max_w = win.getmaxyx()
        box_w = min(max_w - 2, 70)
        box_x = max(0, (max_w - box_w) // 2)
        box_h = max_h - 2

        draw_box(win, 0, box_x, box_h, box_w, " Push ")

        if not check_remote_exists("origin"):
            safe_addstr(win, 3, box_x + 4, "No remote 'origin' configured.",
                        curses.color_pair(PAIR_WARNING))
            safe_addstr(win, 4, box_x + 4, "Add one with: git remote add origin <url>",
                        curses.color_pair(PAIR_INFO))
            draw_separator(win, box_h - 2, box_x, box_w)
            safe_addstr(win, box_h - 1, box_x + 2, "  Esc: Back",
                        curses.color_pair(PAIR_INFO))
            win.refresh()
            key = win.getch()
            if key == 27 or key == curses.KEY_RESIZE:
                return
            continue

        if is_detached_head():
            safe_addstr(win, 3, box_x + 4, "Cannot push: HEAD is detached.",
                        curses.color_pair(PAIR_WARNING))
            safe_addstr(win, 4, box_x + 4, "Switch to a branch first.",
                        curses.color_pair(PAIR_INFO))
            draw_separator(win, box_h - 2, box_x, box_w)
            safe_addstr(win, box_h - 1, box_x + 2, "  Esc: Back",
                        curses.color_pair(PAIR_INFO))
            win.refresh()
            key = win.getch()
            if key == 27 or key == curses.KEY_RESIZE:
                return
            continue

        branch = get_current_branch()
        safe_addstr(win, 2, box_x + 4, f"Push to: origin/{branch}",
                    curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)

        # Show unpushed commits
        stdout, _, code = run_command(
            ["git", "log", f"origin/{branch}..HEAD", "--oneline",
             "--format=%h  %s", "-n", "15"],
            check=False,
        )

        row = 4
        safe_addstr(win, row, box_x + 4, "Unpushed commits:",
                    curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
        row += 1

        if stdout and stdout.strip():
            for line in stdout.strip().split("\n"):
                if row >= box_h - 5:
                    safe_addstr(win, row, box_x + 6, "...", curses.color_pair(PAIR_INFO))
                    break
                safe_addstr(win, row, box_x + 6, line, curses.color_pair(PAIR_NORMAL))
                row += 1
        else:
            safe_addstr(win, row, box_x + 6, "(none — remote is up to date)",
                        curses.color_pair(PAIR_OK))

        # Footer
        draw_separator(win, box_h - 2, box_x, box_w)
        safe_addstr(win, box_h - 1, box_x + 2, "  Enter: Push   Esc: Cancel",
                    curses.color_pair(PAIR_INFO))

        win.refresh()
        key = win.getch()

        if key == 27:  # Esc
            return
        elif key == curses.KEY_RESIZE:
            continue
        elif key in ENTER_KEYS:
            # Push
            safe_addstr(win, box_h - 3, box_x + 4, "Pushing...",
                        curses.color_pair(PAIR_INFO))
            win.refresh()

            _, stderr, code = run_command(["git", "push", "origin", branch])
            if code != 0:
                safe_addstr(win, box_h - 3, box_x + 4,
                            f"Error: {stderr[:box_w - 12]}",
                            curses.color_pair(PAIR_ERROR))
            else:
                safe_addstr(win, box_h - 3, box_x + 4,
                            "Successfully pushed!                    ",
                            curses.color_pair(PAIR_OK) | curses.A_BOLD)

            wait_for_key(win)
            return
