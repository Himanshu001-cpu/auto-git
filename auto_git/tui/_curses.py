"""Cross-platform curses loader for Unix and Windows."""

import sys

try:
    import curses as curses
except ImportError:
    if sys.platform == "win32":
        from auto_git.tui import _win_curses as curses  # type: ignore[no-redef]
    else:
        raise

__all__ = ["curses"]
