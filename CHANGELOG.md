# Changelog

All notable changes to the `auto-git` project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-21

### Added
- Pure-stdlib Windows console compatibility backend (`auto_git/tui/_win_curses.py`) enabling TUI mode on Windows with zero external dependencies.
- Cross-platform curses loader (`auto_git/tui/_curses.py`) that uses stdlib `curses` when available and falls back to the Windows backend on `win32`.

### Fixed
- Removed the Windows launch block in `auto_git/tui/__init__.py` and added clean handling for `curses.error` and `KeyboardInterrupt`.
- Hardened TUI primitives for Windows terminals (`safe_curs_set`, default-color fallback, Numpad Enter support, and dashboard value truncation).
- Removed the `windows-curses` CI installation step so Windows CI validates the zero-dependency backend directly.
- Replaced invalid ignore-existing input with skip-existing in publish-pypi.yml.
- Pinned Linux Python 3.9 CI job to ubuntu-24.04 after Ubuntu 26.04 dropped Python 3.9 toolcache builds.

---

## [1.0.1] - 2026-07-25

### Fixed
- Bumped package version to `1.0.1` to align with PyPI registry.
- Configured OIDC Trusted Publishing in GitHub Actions workflow.

---

## [0.1.1] - 2026-07-25

### Added
- Renamed PyPI package distribution to `auto-git-cli`.
- Opt-in `[tui]` extra installation option (`pip install auto-git-cli[tui]`).
- Dedicated `auto-git-tui` binary script entry point.
- GitHub Actions automated PyPI release workflow (`publish-pypi.yml`).
- Added TUI development status warning in README.

---

## Release Instructions

To create a new release for `auto-git`:

1. Update `__version__` in `auto_git/__init__.py` and `version` in `pyproject.toml`.
2. Document release changes under a new version heading in `CHANGELOG.md`.
3. Create and push a git tag:
   ```bash
   git tag -a v0.1.1 -m "Release v0.1.1"
   git push origin v0.1.1
   ```
4. Create a GitHub Release via `gh` CLI:
   ```bash
   gh release create v0.1.1 --title "v0.1.1 Release" --notes-file CHANGELOG.md
   ```
