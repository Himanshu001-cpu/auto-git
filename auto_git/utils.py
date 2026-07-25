"""Subprocess execution and command utilities."""

import subprocess
import sys
from typing import List, Tuple

from auto_git.colors import Colors, colorize


def run_command(command: List[str], check: bool = True) -> Tuple[str, str, int]:
    """Runs a system command using list-based arguments and returns stdout, stderr, and exit code.

    Avoids shell=True to prevent shell injection vulnerabilities. Handles UTF-8 encoding
    and replaces un-decodable characters gracefully.
    """
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=check,
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.CalledProcessError as e:
        stdout = e.stdout.strip() if e.stdout else ""
        stderr = e.stderr.strip() if e.stderr else ""
        return stdout, stderr, e.returncode
    except FileNotFoundError:
        if command and command[0] == "git":
            print(
                colorize(
                    "Error: 'git' command not found. Please install Git and "
                    "ensure it is in your PATH.",
                    Colors.FAIL,
                )
            )
            sys.exit(1)
        return "", f"Command '{command[0] if command else ''}' not found", 127
