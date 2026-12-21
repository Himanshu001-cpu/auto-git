import unittest
from unittest.mock import patch, MagicMock
import sys
import subprocess

import auto_git

try:
    from auto_git.tui._curses import curses  # noqa: F401
    from auto_git.tui import core as tui_core
    has_curses = True
except Exception:
    tui_core = None
    has_curses = False


class TestAutoGitColors(unittest.TestCase):
    def test_colorize_tty(self):
        with patch.object(sys.stdout, 'isatty', return_value=True):
            colored = auto_git.colorize("Hello", auto_git.Colors.OKGREEN)
            self.assertTrue(colored.startswith(auto_git.Colors.OKGREEN))
            self.assertTrue(colored.endswith(auto_git.Colors.ENDC))

    def test_colorize_non_tty(self):
        with patch.object(sys.stdout, 'isatty', return_value=False):
            plain = auto_git.colorize("Hello", auto_git.Colors.OKGREEN)
            self.assertEqual(plain, "Hello")


class TestRunCommand(unittest.TestCase):
    def test_run_command_success(self):
        stdout, stderr, code = auto_git.run_command([sys.executable, "-c", "print('test_output')"])
        self.assertEqual(stdout, "test_output")
        self.assertEqual(stderr, "")
        self.assertEqual(code, 0)

    @patch("subprocess.run")
    def test_run_command_called_process_error(self, mock_run):
        err = subprocess.CalledProcessError(
            1, ["git", "status"], output="stdout error", stderr="stderr error"
        )
        mock_run.side_effect = err
        stdout, stderr, code = auto_git.run_command(["git", "status"], check=True)
        self.assertEqual(stdout, "stdout error")
        self.assertEqual(stderr, "stderr error")
        self.assertEqual(code, 1)

    @patch("subprocess.run")
    def test_run_command_file_not_found_other(self, mock_run):
        mock_run.side_effect = FileNotFoundError()
        stdout, stderr, code = auto_git.run_command(["custom-cmd"], check=True)
        self.assertEqual(code, 127)
        self.assertIn("Command 'custom-cmd' not found", stderr)


class TestPorcelainParsing(unittest.TestCase):
    def test_parse_porcelain_z_empty(self):
        self.assertEqual(auto_git.parse_porcelain_z(""), [])

    def test_parse_porcelain_z_normal_files(self):
        # M  modified.py\0A  added.py\0 D deleted.txt\0
        raw = "M  modified.py\x00A  added.py\x00 D deleted.txt\x00"
        changes = auto_git.parse_porcelain_z(raw)
        self.assertEqual(len(changes), 3)
        self.assertEqual(changes[0], ("M ", "modified.py"))
        self.assertEqual(changes[1], ("A ", "added.py"))
        self.assertEqual(changes[2], (" D", "deleted.txt"))

    def test_parse_porcelain_z_spaces_and_unicode(self):
        raw = "M  path with spaces/file name.py\x00A  folder/🎉_release.txt\x00"
        changes = auto_git.parse_porcelain_z(raw)
        self.assertEqual(len(changes), 2)
        self.assertEqual(changes[0], ("M ", "path with spaces/file name.py"))
        self.assertEqual(changes[1], ("A ", "folder/🎉_release.txt"))

    def test_parse_porcelain_z_renames_and_copies(self):
        # R  new_path.py\0old_path.py\0
        raw = "R  new_path.py\x00old_path.py\x00C  copy_dst.py\x00copy_src.py\x00"
        changes = auto_git.parse_porcelain_z(raw)
        self.assertEqual(len(changes), 2)
        self.assertEqual(changes[0], ("R ", "old_path.py -> new_path.py"))
        self.assertEqual(changes[1], ("C ", "copy_src.py -> copy_dst.py"))


class TestMergeConflictDetection(unittest.TestCase):
    def test_is_merge_conflict_status(self):
        self.assertTrue(auto_git.is_merge_conflict_status("UU"))
        self.assertTrue(auto_git.is_merge_conflict_status("AA"))
        self.assertTrue(auto_git.is_merge_conflict_status("DD"))
        self.assertTrue(auto_git.is_merge_conflict_status("AU"))
        self.assertTrue(auto_git.is_merge_conflict_status("UA"))
        self.assertFalse(auto_git.is_merge_conflict_status("M "))
        self.assertFalse(auto_git.is_merge_conflict_status("A "))
        self.assertFalse(auto_git.is_merge_conflict_status(" D"))

    def test_check_merge_conflicts(self):
        changes = [
            ("M ", "clean_file.py"),
            ("UU", "conflicting_file.py"),
            ("AA", "another_conflict.py"),
        ]
        conflicts = auto_git.check_merge_conflicts(changes)
        self.assertEqual(conflicts, ["conflicting_file.py", "another_conflict.py"])


class TestGitHubUrlParsing(unittest.TestCase):
    @patch("auto_git.remote.run_command")
    def test_get_github_repo_url_ssh(self, mock_run):
        mock_run.return_value = ("git@github.com:user/my-repo.git", "", 0)
        url = auto_git.get_github_repo_url()
        self.assertEqual(url, "https://github.com/user/my-repo")

    @patch("auto_git.remote.run_command")
    def test_get_github_repo_url_https(self, mock_run):
        mock_run.return_value = ("https://github.com/user/my-repo.git", "", 0)
        url = auto_git.get_github_repo_url()
        self.assertEqual(url, "https://github.com/user/my-repo")

    @patch("auto_git.remote.run_command")
    def test_get_github_repo_url_token(self, mock_run):
        mock_run.return_value = (
            "https://x-access-token:ghp_12345@github.com/user/my-repo.git",
            "",
            0,
        )
        url = auto_git.get_github_repo_url()
        self.assertEqual(url, "https://github.com/user/my-repo")

    @patch("auto_git.remote.run_command")
    def test_get_github_repo_url_none(self, mock_run):
        mock_run.return_value = ("", "", 1)
        url = auto_git.get_github_repo_url()
        self.assertIsNone(url)


class TestAutoCommitMessage(unittest.TestCase):
    def test_generate_auto_commit_message_few_files(self):
        changes = [
            ("M ", "src/app.py"),
            ("A ", "tests/test_app.py"),
        ]
        msg = auto_git.generate_auto_commit_message(changes)
        self.assertIn("Auto-update (", msg)
        self.assertIn("app.py, test_app.py", msg)

    def test_generate_auto_commit_message_many_files(self):
        changes = [
            ("M ", "file1.py"),
            ("M ", "file2.py"),
            ("M ", "file3.py"),
            ("M ", "file4.py"),
            ("M ", "file5.py"),
        ]
        msg = auto_git.generate_auto_commit_message(changes)
        self.assertIn("file1.py, file2.py, file3.py and 2 more", msg)


class TestRemoteCheck(unittest.TestCase):
    @patch("auto_git.remote.run_command")
    def test_check_remote_exists_true(self, mock_run):
        mock_run.return_value = ("origin\nupstream", "", 0)
        self.assertTrue(auto_git.check_remote_exists("origin"))
        self.assertTrue(auto_git.check_remote_exists("upstream"))
        self.assertFalse(auto_git.check_remote_exists("fork"))


@unittest.skipUnless(has_curses, "curses not available on this platform")
class TestTextInput(unittest.TestCase):
    def test_multiline_text_input(self):
        from auto_git.tui.core import text_input
        mock_win = MagicMock()
        mock_win.getmaxyx.return_value = (24, 80)
        # Simulate pressing Enter immediately
        mock_win.getch.return_value = 10

        with (
            patch.object(tui_core.curses, "color_pair", return_value=0),
            patch.object(tui_core.curses, "curs_set"),
        ):
            res = text_input(
                mock_win, 8, 9, 62, "Message: ", "A long commit message test", max_lines=4
            )
        self.assertEqual(res, "A long commit message test")


if __name__ == "__main__":
    unittest.main()
