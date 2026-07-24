import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import main


class SkinPatchCacheTests(unittest.TestCase):
    def test_patch_is_read_once_until_file_identity_changes(self) -> None:
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "patch.json"
            path.write_text(json.dumps({"schema": main.SKIN_PATCH_SCHEMA, "name": "one"}), encoding="utf-8")
            original_read_text = Path.read_text
            reads = 0

            def counting_read_text(current: Path, *args, **kwargs):
                nonlocal reads
                if current.resolve() == path.resolve():
                    reads += 1
                return original_read_text(current, *args, **kwargs)

            main.clear_skin_patch_cache()
            with patch.object(Path, "read_text", new=counting_read_text):
                self.assertEqual(main.load_skin_patch(str(path))["name"], "one")
                self.assertEqual(main.load_skin_patch(str(path))["name"], "one")
                path.write_text(
                    json.dumps({"schema": main.SKIN_PATCH_SCHEMA, "name": "second-version"}),
                    encoding="utf-8",
                )
                self.assertEqual(main.load_skin_patch(str(path))["name"], "second-version")

            self.assertEqual(reads, 2)


class ShortcutBatchTests(unittest.TestCase):
    def test_multiple_shortcuts_use_one_powershell_process(self) -> None:
        rows = [
            {
                "InputPath": "C:\\One.lnk",
                "TargetPath": "C:\\One.exe",
                "Arguments": "",
                "WorkingDirectory": "C:\\",
                "IconLocation": "",
            },
            {
                "InputPath": "C:\\Two.lnk",
                "TargetPath": "C:\\Two.exe",
                "Arguments": "--two",
                "WorkingDirectory": "C:\\",
                "IconLocation": "",
            },
        ]
        completed = SimpleNamespace(returncode=0, stdout=json.dumps(rows))
        with patch.object(main.subprocess, "run", return_value=completed) as run:
            infos = main.shortcut_infos(["C:\\One.lnk", "C:\\Two.lnk"])

        run.assert_called_once()
        self.assertEqual(infos["c:\\one.lnk"]["TargetPath"], "C:\\One.exe")
        self.assertEqual(infos["c:\\two.lnk"]["Arguments"], "--two")


class SkinOperationLockTests(unittest.TestCase):
    def test_dead_process_lock_is_stale_immediately(self) -> None:
        with TemporaryDirectory() as temp_dir:
            lock_path = Path(temp_dir) / main.SKIN_OPERATION_LOCK_NAME
            lock_path.write_text(json.dumps({"pid": 99999999}), encoding="utf-8")

            with patch.object(main, "process_is_running", return_value=False):
                self.assertTrue(main.skin_operation_lock_is_stale(lock_path))

    def test_failed_lock_payload_write_removes_lock_file(self) -> None:
        with TemporaryDirectory() as temp_dir:
            app_dir = Path(temp_dir)
            with (
                patch.object(main.json, "dump", side_effect=OSError("disk error")),
                self.assertRaises(OSError),
            ):
                main.acquire_skin_operation_lock(app_dir, "test")

            self.assertFalse((app_dir / main.SKIN_OPERATION_LOCK_NAME).exists())


if __name__ == "__main__":
    unittest.main()
