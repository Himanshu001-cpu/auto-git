"""TUI view for staging and committing changes."""

from auto_git.tui._curses import curses

from auto_git.tui.core import (
    PAIR_ERROR,
    PAIR_INFO,
    PAIR_NORMAL,
    PAIR_OK,
    draw_box,
    draw_separator,
    safe_addstr,
    text_input,
    wait_for_key,
)
from auto_git.git_ops import generate_auto_commit_message, get_git_status
from auto_git.utils import run_command


def show_commit(win):
    """Stage all changes and commit with a user-editable message."""
    changes = get_git_status()

    while True:
        win.erase()
        max_h, max_w = win.getmaxyx()
        box_w = min(max_w - 2, 70)
        box_x = max(0, (max_w - box_w) // 2)
        box_h = max_h - 2

        draw_box(win, 0, box_x, box_h, box_w, " Commit ")

        if not changes:
            safe_addstr(win, 3, box_x + 4, "No changes to commit.",
                        curses.color_pair(PAIR_OK))
            draw_separator(win, box_h - 2, box_x, box_w)
            safe_addstr(win, box_h - 1, box_x + 2, "  Esc: Back",
                        curses.color_pair(PAIR_INFO))
            win.refresh()
            key = win.getch()
            if key == 27 or key == curses.KEY_RESIZE:
                return
            continue

        # Show file count
        safe_addstr(win, 2, box_x + 4, f"Files to stage: {len(changes)}",
                    curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)

        # Stage
        safe_addstr(win, 4, box_x + 4, "Staging all changes (git add -A)...",
                    curses.color_pair(PAIR_INFO))
        win.refresh()

        _, stderr, code = run_command(["git", "add", "-A"])
        if code != 0:
            safe_addstr(win, 5, box_x + 4, f"Error: {stderr}",
                        curses.color_pair(PAIR_ERROR))
            wait_for_key(win)
            return

        safe_addstr(win, 4, box_x + 4, "Staged.                              ",
                    curses.color_pair(PAIR_OK))

        # Message input
        auto_msg = generate_auto_commit_message(changes)
        safe_addstr(win, 6, box_x + 4, "Commit message (Esc to cancel, Tab to regenerate):",
                    curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)

        # Key hints
        draw_separator(win, box_h - 2, box_x, box_w)
        safe_addstr(win, box_h - 1, box_x + 2,
                    "  Enter: Commit   Tab: Auto-message   Esc: Cancel",
                    curses.color_pair(PAIR_INFO))
        win.refresh()

        # Input loop — handle Tab to regenerate
        current_msg = auto_msg
        while True:
            input_width = box_w - 8
            max_input_lines = max(1, (box_h - 4) - 8 + 1)
            result = text_input(
                win,
                8,
                box_x + 4,
                input_width,
                "Message: ",
                current_msg,
                max_lines=max_input_lines,
            )

            if result is None:
                # Esc pressed — unstage
                run_command(["git", "reset"], check=False)
                return

            if result == "\t" or result.strip() == "":
                # Regenerate auto message on empty input or Tab
                current_msg = generate_auto_commit_message(get_git_status())
                # Clear message lines inside box before redrawing
                for l_idx in range(8, box_h - 2):
                    safe_addstr(win, l_idx, box_x + 1, " " * (box_w - 2))
                continue

            # Commit
            safe_addstr(win, box_h - 3, box_x + 4, "Committing...",
                        curses.color_pair(PAIR_INFO))
            win.refresh()

            _, stderr, code = run_command(["git", "commit", "-m", result])
            if code != 0:
                safe_addstr(win, box_h - 3, box_x + 4, f"Error: {stderr[:box_w - 12]}",
                            curses.color_pair(PAIR_ERROR))
                wait_for_key(win)
                return

            safe_addstr(win, box_h - 3, box_x + 4, "Changes committed!                    ",
                        curses.color_pair(PAIR_OK) | curses.A_BOLD)
            wait_for_key(win)
            return
