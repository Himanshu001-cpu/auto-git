import unittest
from unittest.mock import patch
import pytest

try:
    import curses  # noqa: F401
except Exception:
    pytest.skip("curses not available on this platform", allow_module_level=True)

from auto_git.tui.menu import Menu
from auto_git.tui import launch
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
    def test_tui_launch_windows_exit(self):
        with self.assertRaises(SystemExit):
            launch()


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
