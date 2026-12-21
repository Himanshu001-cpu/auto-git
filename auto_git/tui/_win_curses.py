"""Pure-stdlib Windows console compatibility layer implementing the curses subset used by auto-git.

Uses Win32 Virtual Terminal ANSI sequences with double-buffered row diffing for output
and msvcrt.getwch() for scan-code/VT keyboard input.
"""

import ctypes
import os
import shutil
import sys
import time
from typing import Dict, List, Optional, Tuple

try:
    import msvcrt
except ImportError:
    msvcrt = None  # type: ignore[assignment]


class error(Exception):
    """Exception raised for terminal UI or console state errors."""


# Standard curses color indices
COLOR_BLACK = 0
COLOR_RED = 1
COLOR_GREEN = 2
COLOR_YELLOW = 3
COLOR_BLUE = 4
COLOR_MAGENTA = 5
COLOR_CYAN = 6
COLOR_WHITE = 7

# Attribute bitmasks (low byte holds color pair index)
A_NORMAL = 0
A_BOLD = 1 << 8
A_REVERSE = 1 << 9

# Key codes chosen >= 258 so they never collide with ASCII values
KEY_DOWN = 258
KEY_UP = 259
KEY_LEFT = 260
KEY_RIGHT = 261
KEY_HOME = 262
KEY_BACKSPACE = 263
KEY_DC = 330
KEY_ENTER = 343
KEY_END = 360
KEY_RESIZE = 410
PADENTER = 459

_SCAN_CODE_MAP: Dict[str, int] = {
    "H": KEY_UP,
    "P": KEY_DOWN,
    "K": KEY_LEFT,
    "M": KEY_RIGHT,
    "G": KEY_HOME,
    "O": KEY_END,
    "S": KEY_DC,
}

_VT_SEQUENCE_MAP: Dict[str, int] = {
    "[A": KEY_UP,
    "OA": KEY_UP,
    "[B": KEY_DOWN,
    "OB": KEY_DOWN,
    "[C": KEY_RIGHT,
    "OC": KEY_RIGHT,
    "[D": KEY_LEFT,
    "OD": KEY_LEFT,
    "[H": KEY_HOME,
    "OH": KEY_HOME,
    "[1~": KEY_HOME,
    "[7~": KEY_HOME,
    "[F": KEY_END,
    "OF": KEY_END,
    "[4~": KEY_END,
    "[8~": KEY_END,
    "[3~": KEY_DC,
}

_STD_OUTPUT_HANDLE = -11
_ENABLE_PROCESSED_OUTPUT = 0x0001
_ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
_UTF8_CODEPAGE = 65001

_COLOR_PAIRS: Dict[int, Tuple[int, int]] = {}
_USE_DEFAULT_COLORS = False
_CURSOR_VISIBLE = True
_ACTIVE_WIN: Optional["_WinWindow"] = None


def has_colors() -> bool:
    """Returns True because modern Windows consoles support ANSI color codes."""
    return True


def start_color() -> None:
    """Resets registered color pairs."""
    _COLOR_PAIRS.clear()


def use_default_colors() -> None:
    """Enables terminal default foreground/background colors via color index -1."""
    global _USE_DEFAULT_COLORS
    _USE_DEFAULT_COLORS = True


def init_pair(pair_number: int, fg: int, bg: int) -> None:
    """Registers a foreground/background color pair."""
    _COLOR_PAIRS[pair_number] = (fg, bg)


def color_pair(pair_number: int) -> int:
    """Encodes a color pair number into an attribute bitmask."""
    return pair_number & 0xFF


def curs_set(visibility: int) -> int:
    """Sets cursor visibility (0 hidden, 1+ visible) and returns previous state."""
    global _CURSOR_VISIBLE
    prev = 1 if _CURSOR_VISIBLE else 0
    _CURSOR_VISIBLE = bool(visibility)
    if _ACTIVE_WIN is not None:
        _ACTIVE_WIN._set_cursor_visible(_CURSOR_VISIBLE)
    return prev


def _attr_to_sgr(attr: int) -> str:
    """Translates a curses-style attribute bitmask to an ANSI SGR escape sequence."""
    pair_id = attr & 0xFF
    bold = bool(attr & A_BOLD)
    fg, bg = _COLOR_PAIRS.get(pair_id, (COLOR_WHITE, -1))

    fg_code = 30 + fg if 0 <= fg <= 7 else 39
    if 0 <= bg <= 7:
        bg_code = 40 + bg
    elif _USE_DEFAULT_COLORS:
        bg_code = 49
    else:
        bg_code = 40

    codes = ["0"]
    if bold:
        codes.append("1")
    if attr & A_REVERSE:
        codes.append("7")
    codes.append(str(fg_code))
    codes.append(str(bg_code))
    return f"\x1b[{';'.join(codes)}m"


def _get_terminal_yx() -> Tuple[int, int]:
    """Returns terminal dimensions as (rows, cols) matching curses getmaxyx() order."""
    size = shutil.get_terminal_size(fallback=(80, 24))
    return max(1, size.lines), max(1, size.columns)


def _decode_key(ch: str, console_mod) -> int:
    """Decodes a single character (and any trailing scan/VT bytes) from msvcrt.getwch()."""
    if ch == "\x03":
        raise KeyboardInterrupt

    # Windows extended key prefixes: 0x00 always introduces a scan code,
    # while 0xe0 is a scan-code prefix only when a second code is immediately queued.
    if ch in ("\x00", "\xe0"):
        if ch == "\x00" or console_mod.kbhit():
            scan = console_mod.getwch()
            return _SCAN_CODE_MAP.get(scan, -1)
        return ord(ch)

    if ch == "\x1b":
        if console_mod.kbhit():
            seq = ""
            while len(seq) < 6 and console_mod.kbhit():
                seq += console_mod.getwch()
                if seq in _VT_SEQUENCE_MAP:
                    return _VT_SEQUENCE_MAP[seq]
            return _VT_SEQUENCE_MAP.get(seq, 27)
        return 27

    if ch in ("\r", "\n"):
        return 10
    if ch in ("\x08", "\x7f"):
        return KEY_BACKSPACE
    if ch == "\t":
        return 9
    return ord(ch)


class _WinWindow:
    """Double-buffered full-screen terminal window backed by ANSI escape sequences."""

    def __init__(self, rows: int, cols: int, stream=None) -> None:
        self._stream = stream if stream is not None else sys.stdout
        self._rows = max(1, rows)
        self._cols = max(1, cols)
        self._grid: List[List[Tuple[str, int]]] = [
            [(" ", 0) for _ in range(self._cols)] for _ in range(self._rows)
        ]
        self._prev_grid: Optional[List[List[Tuple[str, int]]]] = None
        self._cursor_y = 0
        self._cursor_x = 0
        self._keypad = True

    def getmaxyx(self) -> Tuple[int, int]:
        """Returns window height and width as (rows, cols)."""
        return self._rows, self._cols

    def keypad(self, yes: bool) -> None:
        """Accepts keypad mode flag for API compatibility with curses."""
        self._keypad = bool(yes)

    def erase(self) -> None:
        """Clears the in-memory screen buffer without emitting clear escapes yet."""
        self._grid = [[(" ", 0) for _ in range(self._cols)] for _ in range(self._rows)]

    def move(self, y: int, x: int) -> None:
        """Moves the logical cursor position within window bounds."""
        if y < 0 or y >= self._rows or x < 0 or x >= self._cols:
            raise error("move() out of bounds")
        self._cursor_y = y
        self._cursor_x = x

    def addstr(self, y: int, x: int, text: str, attr: int = 0) -> None:
        """Writes text into the off-screen buffer at (y, x) clipped to row width."""
        if y < 0 or y >= self._rows or x < 0 or x >= self._cols:
            raise error("addstr() out of bounds")
        content = str(text)
        row = self._grid[y]
        limit = min(self._cols - x, len(content))
        for offset in range(limit):
            ch = content[offset]
            if ch in ("\r", "\n"):
                ch = " "
            row[x + offset] = (ch, attr)
        self._cursor_y = y
        self._cursor_x = min(self._cols - 1, x + limit)

    def _set_cursor_visible(self, visible: bool) -> None:
        self._stream.write("\x1b[?25h" if visible else "\x1b[?25l")
        self._stream.flush()

    def _resize(self, rows: int, cols: int) -> None:
        self._rows = max(1, rows)
        self._cols = max(1, cols)
        self._grid = [[(" ", 0) for _ in range(self._cols)] for _ in range(self._rows)]
        self._prev_grid = None
        # Clear stale glyphs left behind when shrinking the terminal window
        self._stream.write("\x1b[2J")
        self._cursor_y = min(self._cursor_y, self._rows - 1)
        self._cursor_x = min(self._cursor_x, self._cols - 1)

    def refresh(self) -> None:
        """Diffs the off-screen grid against the last rendered frame and writes ANSI updates."""
        chunks: List[str] = ["\x1b[?25l"]
        for r in range(self._rows):
            # Omit the bottom-right cell so Windows console auto-wrap never scrolls the frame
            row_len = max(0, self._cols - 1) if r == self._rows - 1 else self._cols
            row = self._grid[r]
            if (
                self._prev_grid is not None
                and r < len(self._prev_grid)
                and row[:row_len] == self._prev_grid[r][:row_len]
            ):
                continue

            chunks.append(f"\x1b[{r + 1};1H")
            if row_len > 0:
                span_attr = row[0][1]
                span_chars: List[str] = [row[0][0]]
                for c in range(1, row_len):
                    ch, attr = row[c]
                    if attr == span_attr:
                        span_chars.append(ch)
                    else:
                        chunks.append(_attr_to_sgr(span_attr))
                        chunks.append("".join(span_chars))
                        span_attr = attr
                        span_chars = [ch]
                chunks.append(_attr_to_sgr(span_attr))
                chunks.append("".join(span_chars))
            chunks.append("\x1b[0m")

        self._prev_grid = [r[:] for r in self._grid]
        cy = max(0, min(self._cursor_y, self._rows - 1))
        cx = max(0, min(self._cursor_x, self._cols - 1))
        chunks.append(f"\x1b[{cy + 1};{cx + 1}H")
        if _CURSOR_VISIBLE:
            chunks.append("\x1b[?25h")

        self._stream.write("".join(chunks))
        self._stream.flush()

    def getch(self) -> int:
        """Blocks until a key is pressed or the console window is resized."""
        if msvcrt is None:
            raise error("msvcrt is not available on this platform")

        while not msvcrt.kbhit():
            rows, cols = _get_terminal_yx()
            if (rows, cols) != (self._rows, self._cols):
                self._resize(rows, cols)
                return KEY_RESIZE
            time.sleep(0.02)

        ch = msvcrt.getwch()
        return _decode_key(ch, msvcrt)


def _configure_windows_console() -> Tuple[Optional[object], Optional[int], Optional[int]]:
    """Enables VT processing and UTF-8 output on Windows consoles; returns restore handles."""
    if not hasattr(ctypes, "windll"):
        return None, None, None

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.GetStdHandle(_STD_OUTPUT_HANDLE)
    mode = ctypes.c_ulong()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        raise error("Standard output is not an interactive Windows console.")

    orig_mode = int(mode.value)
    new_mode = orig_mode | _ENABLE_PROCESSED_OUTPUT | _ENABLE_VIRTUAL_TERMINAL_PROCESSING
    kernel32.SetConsoleMode(handle, new_mode)

    orig_cp: Optional[int] = None
    try:
        orig_cp = int(kernel32.GetConsoleOutputCP())
        if orig_cp != _UTF8_CODEPAGE:
            kernel32.SetConsoleOutputCP(_UTF8_CODEPAGE)
    except Exception:
        orig_cp = None

    stdout_enc = getattr(sys.stdout, "encoding", "") or ""
    if hasattr(sys.stdout, "reconfigure") and "utf" not in stdout_enc.lower():
        try:
            "┌─┐│└┘├┤▲▼↑↓—".encode(stdout_enc or "utf-8")
        except (LookupError, UnicodeEncodeError):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    return handle, orig_mode, orig_cp


def _restore_windows_console(
    handle: Optional[object], orig_mode: Optional[int], orig_cp: Optional[int]
) -> None:
    """Restores prior Windows console mode and output codepage."""
    if not hasattr(ctypes, "windll"):
        return
    kernel32 = ctypes.windll.kernel32
    if handle is not None and orig_mode is not None:
        try:
            kernel32.SetConsoleMode(handle, orig_mode)
        except Exception:
            pass
    if orig_cp is not None and orig_cp != _UTF8_CODEPAGE:
        try:
            kernel32.SetConsoleOutputCP(orig_cp)
        except Exception:
            pass


def wrapper(func, *args, **kwargs):
    """Initializes the Windows VT alternate screen, runs func(stdscr), and restores state."""
    global _ACTIVE_WIN, _USE_DEFAULT_COLORS, _CURSOR_VISIBLE

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        if os.environ.get("MSYSTEM"):
            raise error(
                "Git Bash (mintty) requires a Windows console; run 'winpty auto-git --tui' "
                "or use Windows Terminal / PowerShell / Command Prompt."
            )
        raise error("Interactive terminal (TTY) required for TUI mode.")

    if msvcrt is None:
        raise error("Windows console input (msvcrt) is unavailable.")

    handle, orig_mode, orig_cp = _configure_windows_console()
    _COLOR_PAIRS.clear()
    _USE_DEFAULT_COLORS = False
    _CURSOR_VISIBLE = True

    sys.stdout.write("\x1b[?1049h\x1b[2J\x1b[H")
    sys.stdout.flush()

    win = _WinWindow(*_get_terminal_yx())
    _ACTIVE_WIN = win
    try:
        return func(win, *args, **kwargs)
    finally:
        _ACTIVE_WIN = None
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()
        _restore_windows_console(handle, orig_mode, orig_cp)
