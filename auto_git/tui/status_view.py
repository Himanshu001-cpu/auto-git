"""TUI view for displaying git status."""

from auto_git.tui._curses import curses

from auto_git.tui.core import (
    PAIR_ERROR, PAIR_HEADER, PAIR_INFO, PAIR_NORMAL, PAIR_OK, PAIR_WARNING,
    draw_box, draw_separator, safe_addstr,
)
from auto_git.git_ops import get_git_status, is_merge_conflict_status


STATUS_LABELS = {
    "M": ("Modified:", PAIR_INFO),
    "A": ("Added:", PAIR_OK),
    "?": ("New:", PAIR_OK),
    "D": ("Deleted:", PAIR_ERROR),
    "R": ("Renamed:", PAIR_HEADER),
    "C": ("Copied:", PAIR_INFO),
}


def show_status(win):
    """Display git status in a scrollable view."""
    changes = get_git_status()
    scroll = 0

    while True:
        win.erase()
        max_h, max_w = win.getmaxyx()
        box_w = min(max_w - 2, 70)
        box_x = max(0, (max_w - box_w) // 2)
        box_h = max_h - 2

        draw_box(win, 0, box_x, box_h, box_w, " Status ")

        if not changes:
            safe_addstr(win, 3, box_x + 4, "No changes detected. Working tree is clean.",
                        curses.color_pair(PAIR_OK))
        else:
            visible = box_h - 8  # header + footer + summary
            end = min(scroll + visible, len(changes))

            row = 2
            for i in range(scroll, end):
                status, path = changes[i]
                status_clean = status.strip()
                first_char = status_clean[0] if status_clean else ""

                if is_merge_conflict_status(status):
                    label, color = "Conflict:", PAIR_ERROR
                else:
                    default_val = (f"({status_clean}):", PAIR_WARNING)
                    label, color = STATUS_LABELS.get(first_char, default_val)

                safe_addstr(win, row, box_x + 4, label.ljust(12),
                            curses.color_pair(color) | curses.A_BOLD)
                max_path = box_w - 20
                display_path = path if len(path) <= max_path else "..." + path[-(max_path - 3):]
                safe_addstr(win, row, box_x + 16, display_path, curses.color_pair(PAIR_NORMAL))
                row += 1

            # Summary line
            row = box_h - 4
            modified = sum(1 for s, _ in changes if "M" in s)
            added = sum(1 for s, _ in changes if "A" in s or "?" in s)
            deleted = sum(1 for s, _ in changes if "D" in s)
            conflicts = sum(1 for s, _ in changes if is_merge_conflict_status(s))

            parts = []
            if modified:
                parts.append(f"{modified} modified")
            if added:
                parts.append(f"{added} added")
            if deleted:
                parts.append(f"{deleted} deleted")
            if conflicts:
                parts.append(f"{conflicts} conflicts")
            summary = ", ".join(parts) if parts else "No changes"
            summary_attr = curses.color_pair(PAIR_NORMAL) | curses.A_BOLD
            safe_addstr(win, row, box_x + 4, summary, summary_attr)

            # Scroll indicators
            if scroll > 0:
                safe_addstr(win, 1, box_x + box_w - 4, " ▲ ", curses.color_pair(PAIR_INFO))
            if end < len(changes):
                safe_addstr(win, box_h - 5, box_x + box_w - 4, " ▼ ", curses.color_pair(PAIR_INFO))

        # Footer
        footer_row = box_h - 2
        draw_separator(win, footer_row, box_x, box_w)
        safe_addstr(win, footer_row + 1, box_x + 2, "  Esc: Back   ↑/↓: Scroll",
                    curses.color_pair(PAIR_INFO))

        win.refresh()
        key = win.getch()

        if key == 27:  # Esc
            return
        elif key in (curses.KEY_UP, ord("k")):
            scroll = max(0, scroll - 1)
        elif key in (curses.KEY_DOWN, ord("j")):
            visible = box_h - 8
            if scroll + visible < len(changes):
                scroll += 1
        elif key == curses.KEY_RESIZE:
            continue
