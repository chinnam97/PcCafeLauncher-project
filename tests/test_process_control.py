from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

import psutil

import process_control


def identity_for_pid(pid: int) -> process_control.ProcessIdentity:
    process = psutil.Process(pid)
    return process_control.ProcessIdentity(
        pid=pid,
        create_time=process.create_time(),
        executable=process_control.canonical_executable_path(process.exe()),
        parent_pid=process.ppid(),
        session_id=process_control.process_session_id(pid),
    )


class ProcessMatchingTests(unittest.TestCase):
    def test_process_descendants_tracks_launcher_handoff(self) -> None:
        launcher = process_control.ProcessIdentity(101, 1.0, "c:/launcher.exe", parent_pid=10)
        game = process_control.ProcessIdentity(102, 2.0, "c:/game.exe", parent_pid=101)
        helper = process_control.ProcessIdentity(103, 3.0, "c:/helper.exe", parent_pid=102)
        unrelated = process_control.ProcessIdentity(104, 4.0, "c:/other.exe", parent_pid=999)

        descendants = process_control.process_descendants(
            (launcher, game, helper, unrelated), (launcher,)
        )

        self.assertEqual(descendants, (game, helper))

    def test_exact_path_match_never_uses_only_the_executable_name(self) -> None:
        first = process_control.ProcessIdentity(101, 1.0, process_control.canonical_executable_path("C:/One/game.exe"))
        second = process_control.ProcessIdentity(102, 2.0, process_control.canonical_executable_path("D:/Two/game.exe"))

        matches = process_control.match_executable((first, second), "C:/One/game.exe")

        self.assertEqual(matches, (first,))

    def test_steam_directory_match_excludes_steam_and_redistributables(self) -> None:
        root = "C:/Steam/steamapps/common/Example"
        game = process_control.ProcessIdentity(
            101,
            1.0,
            process_control.canonical_executable_path(f"{root}/bin/game.exe"),
        )
        redistributable = process_control.ProcessIdentity(
            102,
            2.0,
            process_control.canonical_executable_path(f"{root}/_CommonRedist/vc_redist.x64.exe"),
        )
        steam = process_control.ProcessIdentity(
            103,
            3.0,
            process_control.canonical_executable_path("C:/Steam/steam.exe"),
        )

        matches = process_control.match_steam_install_directory((game, redistributable, steam), root)

        self.assertEqual(matches, (game,))

    def test_steam_directory_match_rejects_broad_or_incomplete_roots(self) -> None:
        process = process_control.ProcessIdentity(
            101,
            1.0,
            process_control.canonical_executable_path("C:/Windows/System32/notepad.exe"),
        )

        for unsafe_root in (
            "C:/",
            "C:/Program Files",
            "C:/Steam",
            "C:/Steam/steamapps",
            "C:/Steam/steamapps/common",
        ):
            with self.subTest(unsafe_root=unsafe_root):
                self.assertEqual(
                    process_control.match_steam_install_directory((process,), unsafe_root),
                    (),
                )

    def test_snapshot_index_matches_exact_executable_without_rescanning(self) -> None:
        first = process_control.ProcessIdentity(
            101,
            1.0,
            process_control.canonical_executable_path("C:/One/game.exe"),
        )
        second = process_control.ProcessIdentity(
            102,
            2.0,
            process_control.canonical_executable_path("D:/Two/game.exe"),
        )
        index = process_control.ProcessSnapshotIndex.build((first, second))

        self.assertEqual(process_control.match_executable(index, "C:/One/game.exe"), (first,))
        self.assertTrue(process_control.identity_in_snapshot(second, index))

    def test_command_line_arguments_distinguish_shared_executable_profiles(self) -> None:
        executable = process_control.canonical_executable_path("C:/Tools/emulator.exe")
        first = process_control.ProcessIdentity(
            101,
            1.0,
            executable,
            command_line=(executable, "--profile", "one"),
        )
        second = process_control.ProcessIdentity(
            102,
            2.0,
            executable,
            command_line=(executable, "--profile", "two"),
        )

        self.assertTrue(process_control.command_line_matches_arguments(first, '--profile "one"'))
        self.assertFalse(process_control.command_line_matches_arguments(second, '--profile "one"'))

    def test_process_snapshot_fails_closed_when_current_session_is_unknown(self) -> None:
        from unittest.mock import patch

        with patch.object(process_control, "current_session_id", return_value=None):
            snapshot = process_control.snapshot_process_index()

        self.assertFalse(snapshot.session_verified)
        self.assertEqual(snapshot.identities, ())


@unittest.skipUnless(process_control.WINDOWS, "Windows process termination integration test")
class WindowsProcessIdentityTests(unittest.TestCase):
    def spawn_sleeper(self) -> subprocess.Popen:
        process = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.addCleanup(self.reap_process, process)
        return process

    @staticmethod
    def reap_process(process: subprocess.Popen) -> None:
        if process.poll() is None:
            process.kill()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass

    def test_stale_creation_time_is_rejected_without_terminating(self) -> None:
        sleeper = self.spawn_sleeper()
        identity = identity_for_pid(sleeper.pid)
        stale = process_control.ProcessIdentity(
            pid=identity.pid,
            create_time=identity.create_time + 1.0,
            executable=identity.executable,
            parent_pid=identity.parent_pid,
            session_id=identity.session_id,
        )

        result = process_control.force_terminate_verified((stale,))

        self.assertFalse(result.terminated)
        self.assertIsNone(sleeper.poll())

    def test_force_stop_only_terminates_the_verified_pid(self) -> None:
        first = self.spawn_sleeper()
        second = self.spawn_sleeper()
        first_identity = identity_for_pid(first.pid)

        result = process_control.force_terminate_verified((first_identity,))
        first.wait(timeout=3)

        self.assertEqual(result.terminated, (first_identity,))
        self.assertIsNotNone(first.poll())
        self.assertIsNone(second.poll())

    def test_snapshot_identity_rejects_path_change(self) -> None:
        sleeper = self.spawn_sleeper()
        identity = identity_for_pid(sleeper.pid)
        wrong_path = process_control.ProcessIdentity(
            pid=identity.pid,
            create_time=identity.create_time,
            executable=process_control.canonical_executable_path("C:/Different/python.exe"),
            parent_pid=identity.parent_pid,
            session_id=identity.session_id,
        )

        self.assertTrue(process_control.identity_is_current(identity))
        self.assertFalse(process_control.identity_is_current(wrong_path))
        self.assertIsNone(sleeper.poll())

    def test_graceful_close_posts_wm_close_to_the_verified_window(self) -> None:
        helper_code = r"""
import pathlib
import sys
import tkinter as tk

ready = pathlib.Path(sys.argv[1])
closed = pathlib.Path(sys.argv[2])
root = tk.Tk()
root.withdraw()

def finish():
    closed.write_text("closed", encoding="utf-8")
    root.destroy()

root.protocol("WM_DELETE_WINDOW", finish)
ready.write_text("ready", encoding="utf-8")
root.after(60000, finish)
root.mainloop()
"""
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            ready = root / "ready"
            closed = root / "closed"
            helper = subprocess.Popen(
                [sys.executable, "-c", helper_code, str(ready), str(closed)],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.addCleanup(self.reap_process, helper)
            deadline = time.monotonic() + 8
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertTrue(ready.exists())
            identity = identity_for_pid(helper.pid)

            result = process_control.request_graceful_close((identity,))
            deadline = time.monotonic() + 8
            while helper.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)

            self.assertEqual(result.signaled, (identity,))
            self.assertEqual(helper.poll(), 0)
            self.assertTrue(closed.exists())


if __name__ == "__main__":
    unittest.main()
