"""Auto-Git Terminal User Interface — old-school curses-based TUI."""

import sys


def launch():
    """Entry point for the TUI. Guards against unsupported platforms."""
    if sys.platform == "win32":
        print("Error: TUI mode requires a Unix-like terminal (Linux/macOS).")
        print("Use the standard CLI instead: auto-git")
        sys.exit(1)
    try:
        import curses
    except ImportError:
        print("Error: curses module not available on this system.")
        print("Use the standard CLI instead: auto-git")
        sys.exit(1)

    from auto_git.tui.dashboard import run_tui
    curses.wrapper(run_tui)
