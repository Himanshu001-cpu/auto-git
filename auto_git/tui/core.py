"""Curses initialization, color pairs, drawing primitives, and input handling."""

from auto_git.tui._curses import curses

# Enter keys covering main Enter, CR/LF, and Windows Numpad Enter
ENTER_KEYS = (curses.KEY_ENTER, 10, 13, getattr(curses, "PADENTER", 459))

# Color pair constants
PAIR_NORMAL = 1
PAIR_HEADER = 2
PAIR_OK = 3
PAIR_WARNING = 4
PAIR_ERROR = 5
PAIR_INFO = 6
PAIR_BLUE = 7
PAIR_SELECTED = 8


def safe_curs_set(visibility):
    """Set cursor visibility, ignoring terminals that do not support it."""
    try:
        curses.curs_set(visibility)
    except curses.error:
        pass


def init_colors():
    """Initialize curses color pairs."""
    if hasattr(curses, "has_colors") and not curses.has_colors():
        return
    curses.start_color()
    default_bg = -1
    try:
        curses.use_default_colors()
    except curses.error:
        default_bg = curses.COLOR_BLACK
    curses.init_pair(PAIR_NORMAL, curses.COLOR_WHITE, default_bg)
    curses.init_pair(PAIR_HEADER, curses.COLOR_MAGENTA, default_bg)
    curses.init_pair(PAIR_OK, curses.COLOR_GREEN, default_bg)
    curses.init_pair(PAIR_WARNING, curses.COLOR_YELLOW, default_bg)
    curses.init_pair(PAIR_ERROR, curses.COLOR_RED, default_bg)
    curses.init_pair(PAIR_INFO, curses.COLOR_CYAN, default_bg)
    curses.init_pair(PAIR_BLUE, curses.COLOR_BLUE, default_bg)
    curses.init_pair(PAIR_SELECTED, curses.COLOR_BLACK, curses.COLOR_WHITE)


def draw_box(win, y, x, h, w, title=""):
    """Draw a box with optional centered title using Unicode box-drawing characters."""
    max_h, max_w = win.getmaxyx()
    if y + h > max_h or x + w > max_w:
        h = min(h, max_h - y)
        w = min(w, max_w - x)
    if h < 2 or w < 2:
        return

    # Top border
    top = "┌" + "─" * (w - 2) + "┐"
    if title:
        title_str = f" {title} "
        start = max(1, (w - len(title_str)) // 2)
        top = "┌" + "─" * (start - 1) + title_str + "─" * (w - 2 - start - len(title_str) + 1) + "┐"
        # Ensure correct length
        if len(top) > w:
            top = top[:w - 1] + "┐"
        elif len(top) < w:
            top = top[:-1] + "─" * (w - len(top)) + "┐"

    safe_addstr(win, y, x, top, curses.color_pair(PAIR_NORMAL))

    # Side borders
    for row in range(1, h - 1):
        if y + row < max_h:
            safe_addstr(win, y + row, x, "│", curses.color_pair(PAIR_NORMAL))
            if x + w - 1 < max_w:
                safe_addstr(win, y + row, x + w - 1, "│", curses.color_pair(PAIR_NORMAL))

    # Bottom border
    bottom = "└" + "─" * (w - 2) + "┘"
    safe_addstr(win, y + h - 1, x, bottom, curses.color_pair(PAIR_NORMAL))


def draw_separator(win, y, x, w):
    """Draw a horizontal separator line."""
    sep = "├" + "─" * (w - 2) + "┤"
    safe_addstr(win, y, x, sep, curses.color_pair(PAIR_NORMAL))


def safe_addstr(win, y, x, text, attr=0):
    """Safely write text to the curses window, clipping to window bounds."""
    max_h, max_w = win.getmaxyx()
    if y < 0 or y >= max_h or x < 0 or x >= max_w:
        return
    available = max_w - x
    if available <= 0:
        return
    text = str(text)[:available]
    try:
        win.addstr(y, x, text, attr)
    except curses.error:
        pass


def draw_statusbar(win, text, attr=None):
    """Draw a status bar at the bottom of the window."""
    max_h, max_w = win.getmaxyx()
    if attr is None:
        attr = curses.color_pair(PAIR_SELECTED)
    bar = text.ljust(max_w - 1)
    safe_addstr(win, max_h - 1, 0, bar, attr)


def confirm_dialog(win, message):
    """Show a yes/no confirmation. Returns True if user presses y."""
    max_h, max_w = win.getmaxyx()
    prompt = f"{message} [y/n] "
    safe_addstr(win, max_h - 2, 2, " " * (max_w - 4))
    safe_addstr(win, max_h - 2, 2, prompt, curses.color_pair(PAIR_WARNING) | curses.A_BOLD)
    win.refresh()
    while True:
        key = win.getch()
        if key in (ord("y"), ord("Y")):
            return True
        if key in (ord("n"), ord("N"), 27):  # 27 = Esc
            return False


def text_input(win, y, x, width, prompt="", prefill="", max_lines=1):
    """Inline or multi-line text input field. Returns entered string or None on Esc."""
    max_h, max_w = win.getmaxyx()
    prompt_len = len(prompt)

    # Calculate available line widths
    w0 = max(1, width - prompt_len)
    w_other = max(1, width) if max_lines > 1 else w0

    total_capacity = w0 + (max_lines - 1) * w_other if max_lines > 1 else w0

    buf = list(prefill)
    if len(buf) > total_capacity:
        buf = buf[:total_capacity]
    cursor = len(buf)
    safe_curs_set(1)

    while True:
        # Determine lines to draw
        lines_to_draw = []
        if max_lines == 1:
            display = "".join(buf)
            if len(display) > w0:
                display = display[len(display) - w0:]
            lines_to_draw.append(display)
        else:
            for l_idx in range(max_lines):
                if l_idx == 0:
                    start_i = 0
                    end_i = min(len(buf), w0)
                else:
                    start_i = w0 + (l_idx - 1) * w_other
                    end_i = min(len(buf), w0 + l_idx * w_other)

                if start_i < len(buf):
                    lines_to_draw.append("".join(buf[start_i:end_i]))
                else:
                    lines_to_draw.append("")

        # Render lines
        for l_idx in range(max_lines):
            line_y = y + l_idx
            if line_y >= max_h - 1:
                break

            if l_idx == 0:
                # Clear line 0 area
                safe_addstr(win, line_y, x, " " * width)
                # Draw prompt
                safe_addstr(
                    win, line_y, x, prompt, curses.color_pair(PAIR_NORMAL) | curses.A_BOLD
                )
                # Draw line 0 text
                if lines_to_draw:
                    safe_addstr(
                        win,
                        line_y,
                        x + prompt_len,
                        lines_to_draw[0],
                        curses.color_pair(PAIR_NORMAL),
                    )
            else:
                # Clear line area
                safe_addstr(win, line_y, x, " " * width)
                # Draw line text
                if l_idx < len(lines_to_draw):
                    safe_addstr(
                        win,
                        line_y,
                        x,
                        lines_to_draw[l_idx],
                        curses.color_pair(PAIR_NORMAL),
                    )

        # Position cursor
        if max_lines == 1:
            cursor_line = 0
            cursor_col = min(cursor, w0)
            cur_y = y
            cur_x = x + prompt_len + cursor_col
        else:
            if cursor < w0:
                cursor_line = 0
                cursor_col = cursor
                cur_y = y
                cur_x = x + prompt_len + cursor_col
            else:
                rem = cursor - w0
                cursor_line = 1 + rem // w_other
                cursor_col = rem % w_other
                if cursor_line >= max_lines:
                    cursor_line = max_lines - 1
                    cursor_col = w_other
                cur_y = y + cursor_line
                cur_x = x + cursor_col

        try:
            win.move(min(cur_y, max_h - 1), min(cur_x, max_w - 1))
        except curses.error:
            pass
        win.refresh()

        key = win.getch()
        if key == 27:  # Esc
            safe_curs_set(0)
            return None
        elif key in ENTER_KEYS:
            safe_curs_set(0)
            return "".join(buf)
        elif key in (9, ord("\t")):  # Tab
            safe_curs_set(0)
            return "\t"
        elif key in (curses.KEY_BACKSPACE, 127, 8):
            if cursor > 0:
                buf.pop(cursor - 1)
                cursor -= 1
        elif key == curses.KEY_DC:  # Delete
            if cursor < len(buf):
                buf.pop(cursor)
        elif key == curses.KEY_LEFT:
            cursor = max(0, cursor - 1)
        elif key == curses.KEY_RIGHT:
            cursor = min(len(buf), cursor + 1)
        elif key == curses.KEY_UP and max_lines > 1:
            if cursor >= w0:
                rem = cursor - w0
                line_idx = 1 + rem // w_other
                col_idx = rem % w_other
                if line_idx == 1:
                    cursor = min(col_idx, w0)
                else:
                    cursor = w0 + (line_idx - 2) * w_other + col_idx
            else:
                cursor = 0
        elif key == curses.KEY_DOWN and max_lines > 1:
            if cursor < w0:
                cursor = min(len(buf), w0 + cursor)
            else:
                rem = cursor - w0
                line_idx = 1 + rem // w_other
                col_idx = rem % w_other
                next_pos = w0 + line_idx * w_other + col_idx
                cursor = min(len(buf), next_pos)
        elif key == curses.KEY_HOME:
            cursor = 0
        elif key == curses.KEY_END:
            cursor = len(buf)
        elif 32 <= key <= 126:  # Printable ASCII
            if len(buf) < total_capacity:
                buf.insert(cursor, chr(key))
                cursor += 1


def wait_for_key(win, message="Press any key to continue..."):
    """Display message and wait for any keypress."""
    max_h, max_w = win.getmaxyx()
    safe_addstr(win, max_h - 2, 2, " " * (max_w - 4))
    safe_addstr(win, max_h - 2, 2, message, curses.color_pair(PAIR_INFO))
    win.refresh()
    win.getch()
