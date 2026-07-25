"""Terminal colors and formatting utilities."""

import os
import sys

# Enable ANSI escape codes on Windows 10 Command Prompt/PowerShell
if sys.platform == "win32":
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        # -11 is STD_OUTPUT_HANDLE, 0x0004 is ENABLE_VIRTUAL_TERMINAL_PROCESSING
        stdout_handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_ulong()
        if kernel32.GetConsoleMode(stdout_handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(stdout_handle, mode.value | 0x0004)
    except Exception:
        try:
            os.system("")
        except Exception:
            pass


class Colors:
    """ANSI Escape Codes for terminal color output."""

    HEADER = "\033[95m"
    OKBLUE = "\033[94m"
    OKCYAN = "\033[96m"
    OKGREEN = "\033[92m"
    WARNING = "\033[93m"
    FAIL = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"


def colorize(text: str, color: str) -> str:
    """Wraps text in ANSI color codes if stdout is attached to a TTY terminal."""
    if sys.stdout.isatty():
        return f"{color}{text}{Colors.ENDC}"
    return text
