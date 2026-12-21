"""TUI view for commit rollback."""

from auto_git.tui._curses import curses

from auto_git.tui.core import (
    PAIR_BLUE, PAIR_ERROR, PAIR_INFO, PAIR_NORMAL, PAIR_OK, PAIR_WARNING,
    draw_box, draw_separator, safe_addstr, confirm_dialog, wait_for_key,
)
from auto_git.tui.menu import Menu
from auto_git.rollback import execute_rollback, fetch_commit_history


RESET_MODES = [
    ("Soft", "--soft", "Keep changes staged in index", PAIR_OK),
    ("Mixed", "--mixed", "Keep changes unstaged in working dir", PAIR_BLUE),
    ("Hard", "--hard", "DISCARD all uncommitted changes", PAIR_ERROR),
]


def show_rollback(win):
    """Show commit history and perform interactive rollback."""
    win.erase()
    max_h, max_w = win.getmaxyx()
    box_w = min(max_w - 2, 70)
    box_x = max(0, (max_w - box_w) // 2)
    box_h = max_h - 2

    draw_box(win, 0, box_x, box_h, box_w, " Rollback ")
    safe_addstr(win, 2, box_x + 4, "Fetching commit history...",
                curses.color_pair(PAIR_INFO))
    win.refresh()

    history = fetch_commit_history()

    if not history["local"]:
        safe_addstr(win, 2, box_x + 4, "No commits found.".ljust(box_w - 8),
                    curses.color_pair(PAIR_WARNING))
        wait_for_key(win)
        return

    # Build menu items from local commits
    items = []
    hashes = []
    for c in history["local"]:
        items.append(f"{c['hash']}  {c['date']}  {c['msg']}")
        hashes.append(c["hash"])

    menu = Menu(items)
    safe_addstr(win, 2, box_x + 4, "Select commit to rollback to:".ljust(box_w - 8),
                curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)

    menu_y = 4
    menu_height = box_h - 8

    # Step 1: Select commit
    while True:
        for row in range(menu_y, menu_y + menu_height):
            safe_addstr(win, row, box_x + 1, " " * (box_w - 2))
        menu.render(win, menu_y, box_x + 2, menu_height, box_w - 4)
        draw_separator(win, box_h - 2, box_x, box_w)
        safe_addstr(win, box_h - 1, box_x + 2, "  Enter: Select   Esc: Cancel",
                    curses.color_pair(PAIR_INFO))
        win.refresh()

        key = win.getch()
        if key == 27:
            return
        if key == curses.KEY_RESIZE:
            return

        selected = menu.handle_key(key, menu_height)
        if selected is not None:
            target = hashes[menu.selected_index]
            break

    # Step 2: Select reset type
    mode_menu = Menu([f"{name} — {desc}" for name, _, desc, _ in RESET_MODES])

    win.erase()
    draw_box(win, 0, box_x, box_h, box_w, " Rollback ")
    safe_addstr(win, 2, box_x + 4, f"Reset to: {target}",
                curses.color_pair(PAIR_NORMAL) | curses.A_BOLD)
    safe_addstr(win, 3, box_x + 4, "Select reset type:",
                curses.color_pair(PAIR_NORMAL))

    while True:
        for row in range(5, 5 + 5):
            safe_addstr(win, row, box_x + 1, " " * (box_w - 2))
        mode_menu.render(win, 5, box_x + 2, 5, box_w - 4)
        draw_separator(win, box_h - 2, box_x, box_w)
        safe_addstr(win, box_h - 1, box_x + 2, "  Enter: Confirm   Esc: Cancel",
                    curses.color_pair(PAIR_INFO))
        win.refresh()

        key = win.getch()
        if key == 27:
            return
        if key == curses.KEY_RESIZE:
            return

        selected = mode_menu.handle_key(key, 5)
        if selected is not None:
            idx = mode_menu.selected_index
            _, mode, _, _ = RESET_MODES[idx]

            # Hard reset needs extra confirmation
            if mode == "--hard":
                if not confirm_dialog(win, "HARD reset will DISCARD changes. Proceed?"):
                    continue

            safe_addstr(win, 10, box_x + 4, f"Performing git reset {mode} {target}...",
                        curses.color_pair(PAIR_INFO))
            win.refresh()

            success, message = execute_rollback(target, mode)
            color = PAIR_OK if success else PAIR_ERROR
            safe_addstr(win, 11, box_x + 4, message[:box_w - 8],
                        curses.color_pair(color) | curses.A_BOLD)
            wait_for_key(win)
            return
