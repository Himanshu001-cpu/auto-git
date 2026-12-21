"""TUI view for branch listing, switching, and creation."""

from auto_git.tui._curses import curses

from auto_git.tui.core import (
    PAIR_ERROR, PAIR_INFO, PAIR_OK, PAIR_WARNING,
    draw_box, draw_separator, safe_addstr, text_input, wait_for_key,
)
from auto_git.tui.menu import Menu
from auto_git.branch import create_and_switch_branch, list_local_branches, switch_to_branch
from auto_git.git_ops import get_current_branch


def show_branches(win):
    """Display branches with switch and create support."""
    while True:
        branches = list_local_branches()
        current = get_current_branch()
        display_items = []
        for b in branches:
            marker = " * current" if b == current else ""
            display_items.append(f"{b}{marker}")

        menu = Menu(display_items)
        win.erase()
        max_h, max_w = win.getmaxyx()
        box_w = min(max_w - 2, 70)
        box_x = max(0, (max_w - box_w) // 2)
        box_h = max_h - 2
        draw_box(win, 0, box_x, box_h, box_w, " Branches ")
        menu_y = 2
        menu_height = box_h - 6

        while True:
            for row in range(menu_y, menu_y + menu_height):
                safe_addstr(win, row, box_x + 1, " " * (box_w - 2))
            menu.render(win, menu_y, box_x + 2, menu_height, box_w - 4)
            draw_separator(win, box_h - 2, box_x, box_w)
            safe_addstr(win, box_h - 1, box_x + 2,
                        "  Enter: Switch   n: New Branch   Esc: Back",
                        curses.color_pair(PAIR_INFO))
            win.refresh()
            key = win.getch()

            if key == 27:
                return
            elif key == curses.KEY_RESIZE:
                break
            elif key in (ord("n"), ord("N")):
                safe_addstr(win, box_h - 3, box_x + 4, " " * (box_w - 8))
                result = text_input(win, box_h - 3, box_x + 4, box_w - 8, "New branch: ")
                if result and result.strip():
                    name = result.strip()
                    ok, err = create_and_switch_branch(name)
                    msg = f"Created '{name}'!" if ok else f"Error: {err}"
                    color = PAIR_OK if ok else PAIR_ERROR
                    safe_addstr(win, box_h - 3, box_x + 4, msg[:box_w-8],
                                curses.color_pair(color) | curses.A_BOLD)
                    wait_for_key(win)
                break
            else:
                selected = menu.handle_key(key, menu_height)
                if selected is not None:
                    branch_name = selected.replace(" * current", "").strip()
                    if branch_name == current:
                        safe_addstr(win, box_h - 3, box_x + 4,
                                    f"Already on '{branch_name}'".ljust(box_w - 8),
                                    curses.color_pair(PAIR_WARNING))
                        win.refresh()
                        win.getch()
                    else:
                        ok, err = switch_to_branch(branch_name)
                        msg = f"Switched to '{branch_name}'" if ok else f"Error: {err}"
                        color = PAIR_OK if ok else PAIR_ERROR
                        safe_addstr(win, box_h - 3, box_x + 4, msg[:box_w-8],
                                    curses.color_pair(color) | curses.A_BOLD)
                        wait_for_key(win)
                    break
