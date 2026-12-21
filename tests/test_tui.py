import io
import os
import unittest
from unittest.mock import MagicMock, patch
import pytest

try:
    from auto_git.tui._curses import curses
except Exception:
    pytest.skip("curses not available on this platform", allow_module_level=True)

from auto_git.tui import _win_curses, launch
from auto_git.tui.dashboard import run_tui
from auto_git.tui.menu import Menu
from auto_git import (
    list_local_branches,
    switch_to_branch,
    create_and_switch_branch,
    validate_rollback_target,
    build_pr_compare_url,
)


class TestMenuComponent(unittest.TestCase):
    def test_menu_initialization(self):
        items = ["Item 1", "Item 2", "Item 3"]
        menu = Menu(items)
        self.assertEqual(menu.selected_index, 0)
        self.assertEqual(menu.selected_item, "Item 1")

    def test_menu_navigation_down_up(self):
        items = ["Option A", "Option B", "Option C"]
        menu = Menu(items)

        # Move down (j / KEY_DOWN)
        menu.handle_key(ord("j"), visible_height=5)
        self.assertEqual(menu.selected_index, 1)
        self.assertEqual(menu.selected_item, "Option B")

        # Move down again
        menu.handle_key(ord("j"), visible_height=5)
        self.assertEqual(menu.selected_index, 2)

        # Wrap around to top
        menu.handle_key(ord("j"), visible_height=5)
        self.assertEqual(menu.selected_index, 0)

        # Move up (k / KEY_UP) - wrap to bottom
        menu.handle_key(ord("k"), visible_height=5)
        self.assertEqual(menu.selected_index, 2)

    def test_menu_select_item(self):
        items = ["First", "Second"]
        menu = Menu(items)
        selected = menu.handle_key(10, visible_height=5)  # Enter key (10)
        self.assertEqual(selected, "First")


class TestTUILaunchGuard(unittest.TestCase):
    @patch("sys.platform", "win32")
    @patch("auto_git.tui._curses.curses.wrapper")
    def test_tui_launch_runs_on_windows(self, mock_wrapper):
        launch()
        mock_wrapper.assert_called_once_with(run_tui)

    @patch("auto_git.tui._curses.curses.wrapper")
    def test_tui_launch_handles_curses_error(self, mock_wrapper):
        mock_wrapper.side_effect = curses.error("no tty")
        with self.assertRaises(SystemExit) as ctx:
            launch()
        self.assertEqual(ctx.exception.code, 1)


class TestWinCursesBackend(unittest.TestCase):
    def test_win_window_draw_and_incremental_refresh(self):
        stream = io.StringIO()
        win = _win_curses._WinWindow(10, 40, stream=stream)
        _win_curses.start_color()
        _win_curses.use_default_colors()
        _win_curses.init_pair(1, _win_curses.COLOR_GREEN, -1)

        win.addstr(1, 2, "Hello", _win_curses.color_pair(1) | _win_curses.A_BOLD)
        win.move(2, 3)
        win.refresh()
        first_frame = stream.getvalue()
        self.assertIn("\x1b[2;1H", first_frame)
        self.assertIn("\x1b[0;1;32;49m", first_frame)
        self.assertIn("Hello", first_frame)

        # Second refresh with unchanged buffer should not re-emit row 2 text
        stream.truncate(0)
        stream.seek(0)
        win.refresh()
        second_frame = stream.getvalue()
        self.assertNotIn("Hello", second_frame)

        # Erase + refresh should clear the previously drawn row
        stream.truncate(0)
        stream.seek(0)
        win.erase()
        win.refresh()
        cleared_frame = stream.getvalue()
        self.assertIn("\x1b[2;1H", cleared_frame)
        self.assertNotIn("Hello", cleared_frame)

    def test_win_window_bounds_validation(self):
        win = _win_curses._WinWindow(5, 10, stream=io.StringIO())
        with self.assertRaises(_win_curses.error):
            win.addstr(-1, 0, "x")
        with self.assertRaises(_win_curses.error):
            win.move(99, 99)

    def test_win_curses_decode_special_and_ascii_keys(self):
        def _fake_console(keys):
            queue = list(keys)
            mod = MagicMock()
            mod.kbhit.side_effect = lambda: len(queue) > 0
            mod.getwch.side_effect = lambda: queue.pop(0)
            return mod

        scan_cases = [
            (["\xe0", "H"], _win_curses.KEY_UP),
            (["\xe0", "P"], _win_curses.KEY_DOWN),
            (["\xe0", "K"], _win_curses.KEY_LEFT),
            (["\xe0", "M"], _win_curses.KEY_RIGHT),
            (["\xe0", "G"], _win_curses.KEY_HOME),
            (["\xe0", "O"], _win_curses.KEY_END),
            (["\xe0", "S"], _win_curses.KEY_DC),
            (["\x00", ";"], -1),
        ]
        for seq, expected in scan_cases:
            console = _fake_console(seq)
            self.assertEqual(_win_curses._decode_key(console.getwch(), console), expected)

        # ANSI VT sequence
        vt_console = _fake_console(["[", "A"])
        self.assertEqual(_win_curses._decode_key("\x1b", vt_console), _win_curses.KEY_UP)

        # Standalone Esc when no follow-up bytes are queued
        esc_console = _fake_console([])
        self.assertEqual(_win_curses._decode_key("\x1b", esc_console), 27)

        # Literal character with code 0xe0 when no scan code follows
        lit_console = _fake_console([])
        self.assertEqual(_win_curses._decode_key("\xe0", lit_console), ord("\xe0"))

        # Standard control/ASCII keys
        empty_console = _fake_console([])
        self.assertEqual(_win_curses._decode_key("\r", empty_console), 10)
        self.assertEqual(_win_curses._decode_key("\x08", empty_console), _win_curses.KEY_BACKSPACE)
        self.assertEqual(_win_curses._decode_key("\t", empty_console), 9)
        self.assertEqual(_win_curses._decode_key("q", empty_console), ord("q"))

        with self.assertRaises(KeyboardInterrupt):
            _win_curses._decode_key("\x03", empty_console)

    def test_win_window_detects_terminal_resize(self):
        stream = io.StringIO()
        win = _win_curses._WinWindow(24, 80, stream=stream)
        fake_msvcrt = MagicMock()
        fake_msvcrt.kbhit.return_value = False
        with (
            patch.object(_win_curses, "msvcrt", fake_msvcrt),
            patch.object(_win_curses, "_get_terminal_yx", return_value=(30, 100)),
        ):
            key = win.getch()
        self.assertEqual(key, _win_curses.KEY_RESIZE)
        self.assertEqual(win.getmaxyx(), (30, 100))

    def test_win_curses_wrapper_rejects_non_tty(self):
        with patch("sys.stdin.isatty", return_value=False):
            with self.assertRaises(_win_curses.error):
                _win_curses.wrapper(lambda w: None)

        with (
            patch("sys.stdin.isatty", return_value=False),
            patch.dict(os.environ, {"MSYSTEM": "MINGW64"}),
        ):
            with self.assertRaises(_win_curses.error) as ctx:
                _win_curses.wrapper(lambda w: None)
            self.assertIn("winpty", str(ctx.exception))


class TestExtractedLogic(unittest.TestCase):
    @patch("auto_git.branch.run_command")
    def test_list_local_branches(self, mock_run):
        mock_run.return_value = ("* main\n  feature/auth\n  dev\n", "", 0)
        branches = list_local_branches()
        self.assertEqual(branches, ["main", "feature/auth", "dev"])

    @patch("auto_git.branch.run_command")
    def test_switch_to_branch_success(self, mock_run):
        mock_run.return_value = ("", "", 0)
        success, msg = switch_to_branch("feature/auth")
        self.assertTrue(success)
        self.assertEqual(msg, "")

    @patch("auto_git.branch.run_command")
    def test_switch_to_branch_failure(self, mock_run):
        mock_run.return_value = (
            "",
            "error: pathspec 'missing' did not match any file(s)",
            1,
        )
        success, msg = switch_to_branch("missing")
        self.assertFalse(success)
        self.assertIn("did not match", msg)

    @patch("auto_git.branch.run_command")
    def test_create_and_switch_branch_success(self, mock_run):
        mock_run.return_value = ("", "", 0)
        success, msg = create_and_switch_branch("feature/new")
        self.assertTrue(success)
        self.assertEqual(msg, "")

    @patch("auto_git.rollback.run_command")
    def test_validate_rollback_target_valid(self, mock_run):
        mock_run.return_value = ("commit\n", "", 0)
        valid, msg = validate_rollback_target("a1b2c3d", ["a1b2c3d"])
        self.assertTrue(valid)

    @patch("auto_git.rollback.run_command")
    def test_validate_rollback_target_invalid(self, mock_run):
        mock_run.return_value = ("", "fatal: Not a valid object name", 128)
        valid, msg = validate_rollback_target("invalid_hash", ["a1b2c3d"])
        self.assertFalse(valid)

    @patch("auto_git.pull_request.get_github_repo_url")
    def test_build_pr_compare_url(self, mock_url):
        mock_url.return_value = "https://github.com/user/repo"
        url = build_pr_compare_url("feature/test", "main")
        expected_url = (
            "https://github.com/user/repo/compare/main...feature/test?expand=1"
        )
        self.assertEqual(url, expected_url)


if __name__ == "__main__":
    unittest.main()
