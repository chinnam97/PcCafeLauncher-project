import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import main


class AtomicPersistenceTests(unittest.TestCase):
    def test_atomic_write_failure_preserves_existing_json_and_removes_temp(self) -> None:
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "settings.json"
            path.write_text('{"value": "old"}\n', encoding="utf-8")

            with (
                patch.object(main.os, "replace", side_effect=OSError("locked")),
                self.assertRaises(OSError),
            ):
                main.atomic_write_json(path, {"value": "new"}, "test")

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"value": "old"})
            self.assertFalse(path.with_name(".settings.json.test.tmp").exists())

    def test_skin_settings_save_failure_preserves_existing_file(self) -> None:
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "launcher_skin.json"
            original = main.SkinSettings(preset="Arcade Dark", accent="#4dd39d")
            original.save(path)

            changed = main.SkinSettings(preset="Arcade Dark", accent="#ffffff")
            with (
                patch.object(main.os, "replace", side_effect=OSError("locked")),
                self.assertRaises(OSError),
            ):
                changed.save(path)

            loaded = main.SkinSettings.load(path)
            self.assertEqual(loaded.accent, original.accent)


class LauncherStorePersistenceTests(unittest.TestCase):
    def test_load_keeps_valid_items_when_another_record_has_invalid_types(self) -> None:
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "launcher_apps.json"
            path.write_text(
                json.dumps(
                    {
                        "schemaVersion": main.APP_LIST_SCHEMA_VERSION,
                        "items": [
                            {"id": "valid", "name": "Valid", "path": "C:/valid.exe"},
                            {"id": ["invalid"], "name": 123, "path": 456, "category": 789},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            store = main.LauncherStore(path)

            store.load()

            self.assertEqual(len(store.items), 2)
            self.assertEqual(store.items[0].name, "Valid")
            self.assertIsInstance(store.items[1].id, str)
            self.assertEqual(store.items[1].name, "Untitled")
            self.assertEqual(store.items[1].path, "")
            self.assertEqual(store.items[1].category, "General")

    def test_load_replaces_duplicate_item_ids_without_dropping_items(self) -> None:
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "launcher_apps.json"
            path.write_text(
                json.dumps(
                    {
                        "schemaVersion": main.APP_LIST_SCHEMA_VERSION,
                        "items": [
                            {"id": "duplicate", "name": "One", "path": "C:/one.exe"},
                            {"id": "duplicate", "name": "Two", "path": "C:/two.exe"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            store = main.LauncherStore(path)

            store.load()

            self.assertEqual(len(store.items), 2)
            self.assertEqual(len({item.id for item in store.items}), 2)

    def test_save_failure_restores_last_persisted_memory_and_disk_state(self) -> None:
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "launcher_apps.json"
            store = main.LauncherStore(path)
            store.items = [main.LauncherItem(id="item-1", name="Original", path="C:/app.exe")]
            self.assertTrue(store.save())

            store.items[0].name = "Changed"
            with (
                patch.object(main.os, "replace", side_effect=OSError("locked")),
                patch.object(main.QMessageBox, "warning"),
            ):
                saved = store.save()

            self.assertFalse(saved)
            self.assertEqual(store.items[0].name, "Original")
            on_disk = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(on_disk["items"][0]["name"], "Original")


if __name__ == "__main__":
    unittest.main()
