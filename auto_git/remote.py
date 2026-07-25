"""Git remote management, GitHub URL parsing, and GitHub CLI integration."""

import os
import re
import subprocess
from typing import Optional

from auto_git.colors import Colors, colorize
from auto_git.utils import run_command


def check_remote_exists(remote_name: str = "origin") -> bool:
    """Checks if the specified remote exists."""
    stdout, _, _ = run_command(["git", "remote"])
    remotes = [r.strip() for r in stdout.split("\n") if r.strip()]
    return remote_name in remotes


def get_github_repo_url() -> Optional[str]:
    """Retrieves the HTTP base URL of the remote GitHub repository."""
    stdout, _, _ = run_command(["git", "remote", "get-url", "origin"], check=False)
    if not stdout:
        return None

    url = stdout.strip()

    # 1. Clean up username/password or token from URL if present
    if url.startswith("http://") or url.startswith("https://"):
        if "@github.com" in url:
            parts = url.split("@github.com/")
            if len(parts) > 1:
                path = parts[1]
                if path.endswith(".git"):
                    path = path[:-4]
                return f"https://github.com/{path}"
        else:
            match = re.match(r"https?://github\.com/(.+?)(?:\.git)?$", url)
            if match:
                return f"https://github.com/{match.group(1)}"

    # 2. SSH format
    if "github.com" in url:
        if url.startswith("git@") or "git@github.com" in url:
            parts = []
            if "github.com:" in url:
                parts = url.split("github.com:")
            elif "github.com/" in url:
                parts = url.split("github.com/")

            if len(parts) > 1:
                path = parts[1]
                if path.endswith(".git"):
                    path = path[:-4]
                return f"https://github.com/{path}"

    if "github.com" in url:
        if url.endswith(".git"):
            url = url[:-4]
        return url

    return None


def is_gh_cli_authenticated() -> bool:
    """Checks if gh CLI is installed and authenticated."""
    _, _, code = run_command(["gh", "--version"], check=False)
    if code != 0:
        return False
    _, _, auth_code = run_command(["gh", "auth", "status"], check=False)
    return auth_code == 0


def authenticate_gh_cli() -> bool:
    """Starts the GitHub CLI authentication flow using GitHub.com, HTTPS, and web browser login."""
    print(colorize("\nGitHub CLI (gh) is not authenticated.", Colors.WARNING))
    print(
        colorize(
            "Starting authentication flow for GitHub.com using HTTPS and web browser login...",
            Colors.OKBLUE,
        )
    )
    result = subprocess.run(
        ["gh", "auth", "login", "-h", "github.com", "-p", "https", "-w"]
    )
    if result.returncode == 0:
        print(colorize("Successfully authenticated with GitHub CLI!", Colors.OKGREEN))
        return True
    else:
        print(
            colorize(
                "GitHub CLI authentication failed or was cancelled.", Colors.WARNING
            )
        )
        return False


def get_github_username() -> str:
    """Attempts to find the logged-in GitHub username."""
    # 1. Try gh CLI
    stdout, _, code = run_command(["gh", "api", "user", "--jq", ".login"], check=False)
    if code == 0 and stdout:
        return stdout.strip()

    # 2. Try git config
    stdout, _, code = run_command(["git", "config", "--global", "github.user"], check=False)
    if code == 0 and stdout:
        return stdout.strip()

    stdout, _, code = run_command(["git", "config", "--global", "user.name"], check=False)
    if code == 0 and stdout:
        name = stdout.strip()
        if " " not in name:
            return name

    # 3. Fallback to OS user name
    try:
        return os.getlogin()
    except Exception:
        return "username"


def is_repo_name_available(username: str, repo_name: str) -> bool:
    """Checks if a repository name is available on the user's GitHub account."""
    _, _, code = run_command(
        ["gh", "repo", "view", f"{username}/{repo_name}"], check=False
    )
    return code != 0


def get_available_repo_name(username: str, base_name: str) -> str:
    """Finds an available repository name close to the base name."""
    clean_name = re.sub(r"[^a-zA-Z0-9\-_]", "-", base_name).lower()
    if is_repo_name_available(username, clean_name):
        return clean_name

    counter = 1
    while True:
        candidate = f"{clean_name}-{counter}"
        if is_repo_name_available(username, candidate):
            return candidate
        counter += 1
