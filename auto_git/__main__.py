"""Main entrypoint module for auto_git when run with `python -m auto_git`."""

import sys


if __name__ == "__main__":
    if "--tui" in sys.argv:
        sys.argv.remove("--tui")
        from auto_git.tui import launch
        launch()
    else:
        from auto_git.cli import main
        main()
