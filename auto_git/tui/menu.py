"""Reusable scrollable arrow-key menu component."""

from auto_git.tui._curses import curses

from auto_git.tui.core import ENTER_KEYS, PAIR_NORMAL, PAIR_SELECTED, PAIR_INFO, safe_addstr


class Menu:
    """A scrollable, keyboard-navigable selection list.

    Renders inside a given region and handles arrow keys, j/k, Enter, and Esc.
    """

    def __init__(self, items, title="", footer=""):
        self.items = list(items)
        self.title = title
        self.footer = footer
        self.cursor = 0
        self.scroll_offset = 0

    def render(self, win, y, x, max_height, max_width):
        """Draw the menu at position (y, x) within the curses window."""
        if not self.items:
            safe_addstr(win, y, x + 2, "(empty)", curses.color_pair(PAIR_INFO))
            return

        visible_count = max_height
        if self.scroll_offset > 0:
            safe_addstr(win, y, x + 2, "  ▲ more", curses.color_pair(PAIR_INFO))
            y += 1
            visible_count -= 1

        has_more_below = self.scroll_offset + visible_count < len(self.items)
        if has_more_below:
            visible_count -= 1

        end = min(self.scroll_offset + visible_count, len(self.items))
        for i in range(self.scroll_offset, end):
            row = y + (i - self.scroll_offset)
            item_text = self.items[i]
            if len(item_text) > max_width - 6:
                item_text = item_text[:max_width - 9] + "..."

            if i == self.cursor:
                line = f"  > {item_text}"
                attr = curses.color_pair(PAIR_SELECTED) | curses.A_BOLD
            else:
                line = f"    {item_text}"
                attr = curses.color_pair(PAIR_NORMAL)

            safe_addstr(win, row, x, line.ljust(max_width), attr)

        if has_more_below:
            safe_addstr(
                win, y + (end - self.scroll_offset), x + 2,
                "  ▼ more", curses.color_pair(PAIR_INFO)
            )

    def handle_key(self, key, visible_height):
        """Process a keypress. Returns the selected item string on Enter, None otherwise."""
        if not self.items:
            return None

        if key in (curses.KEY_UP, ord("k")):
            if self.cursor > 0:
                self.cursor -= 1
                if self.cursor < self.scroll_offset:
                    self.scroll_offset = self.cursor
            else:
                # Wrap to bottom
                self.cursor = len(self.items) - 1
                self.scroll_offset = max(0, len(self.items) - visible_height)
        elif key in (curses.KEY_DOWN, ord("j")):
            if self.cursor < len(self.items) - 1:
                self.cursor += 1
                if self.cursor >= self.scroll_offset + visible_height:
                    self.scroll_offset = self.cursor - visible_height + 1
            else:
                # Wrap to top
                self.cursor = 0
                self.scroll_offset = 0
        elif key in ENTER_KEYS:
            return self.items[self.cursor]

        return None

    @property
    def selected_index(self):
        return self.cursor

    @property
    def selected_item(self):
        if self.items:
            return self.items[self.cursor]
        return None
