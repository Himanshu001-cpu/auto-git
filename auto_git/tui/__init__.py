"""Auto-Git Terminal User Interface — cross-platform curses-based TUI."""

import sys


def launch():
    """Entry point for the TUI across Linux, macOS, and Windows."""
    try:
        from auto_git.tui._curses import curses
    except ImportError:
        print("Error: curses module not available on this system.")
        print("Use the standard CLI instead: auto-git")
        sys.exit(1)

    from auto_git.tui.dashboard import run_tui

    try:
        curses.wrapper(run_tui)
    except KeyboardInterrupt:
        pass
    except curses.error as exc:
        print(f"Error: Unable to initialize terminal UI ({exc}).")
        print("Use the standard CLI instead: auto-git")
        sys.exit(1)
