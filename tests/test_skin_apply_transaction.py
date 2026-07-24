import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import main


class SkinApplyTransactionTests(unittest.TestCase):
    def test_metadata_failure_restores_assets_and_existing_skin_json(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            app_dir = root / "app"
            asset_path = app_dir / "skins" / "patches" / "demo.json"
            asset_path.parent.mkdir(parents=True)
            asset_path.write_text("OLD ASSET", encoding="utf-8")
            skin_path = app_dir / "launcher_skin.json"
            original_settings = {"schemaVersion": 1, "patch_file": "skins/patches/old.json"}
            skin_path.write_text(json.dumps(original_settings), encoding="utf-8")

            bundle_path = root / "skin.zip"
            reference = "skins/patches/demo.json"
            with zipfile.ZipFile(bundle_path, "w") as bundle:
                bundle.writestr(reference, "NEW ASSET")

            manifest = {"patch": {"path": reference}}
            original_atomic_write = main.atomic_write_json

            def fail_metadata(path: Path, data: dict, token: str) -> None:
                if path.name == "metadata.json":
                    raise OSError("metadata unavailable")
                original_atomic_write(path, data, token)

            with (
                zipfile.ZipFile(bundle_path) as bundle,
                patch.object(main, "atomic_write_json", side_effect=fail_metadata),
                self.assertRaises(OSError),
            ):
                main.apply_validated_skin_bundle(
                    bundle,
                    {reference: reference},
                    manifest,
                    {},
                    app_dir,
                )

            self.assertEqual(asset_path.read_text(encoding="utf-8"), "OLD ASSET")
            self.assertEqual(json.loads(skin_path.read_text(encoding="utf-8")), original_settings)

    def test_metadata_failure_removes_skin_json_created_by_failed_apply(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            app_dir = root / "app"
            bundle_path = root / "skin.zip"
            reference = "skins/patches/demo.json"
            with zipfile.ZipFile(bundle_path, "w") as bundle:
                bundle.writestr(reference, "NEW ASSET")

            original_atomic_write = main.atomic_write_json

            def fail_metadata(path: Path, data: dict, token: str) -> None:
                if path.name == "metadata.json":
                    raise OSError("metadata unavailable")
                original_atomic_write(path, data, token)

            with (
                zipfile.ZipFile(bundle_path) as bundle,
                patch.object(main, "atomic_write_json", side_effect=fail_metadata),
                self.assertRaises(OSError),
            ):
                main.apply_validated_skin_bundle(
                    bundle,
                    {reference: reference},
                    {"patch": {"path": reference}},
                    {},
                    app_dir,
                )

            self.assertFalse((app_dir / "launcher_skin.json").exists())
            self.assertFalse((app_dir / reference).exists())

    def test_restore_rejects_tampered_backup_asset(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            app_dir = root / "app"
            reference = "skins/patches/demo.json"
            asset_path = app_dir / reference
            asset_path.parent.mkdir(parents=True)
            asset_path.write_text("ORIGINAL", encoding="utf-8")
            (app_dir / "launcher_skin.json").write_text('{"schemaVersion": 1}\n', encoding="utf-8")
            bundle_path = root / "skin.zip"
            with zipfile.ZipFile(bundle_path, "w") as bundle:
                bundle.writestr(reference, "APPLIED")

            with zipfile.ZipFile(bundle_path) as bundle:
                result = main.apply_validated_skin_bundle(
                    bundle,
                    {reference: reference},
                    {"patch": {"path": reference}},
                    {},
                    app_dir,
                )

            backup_asset = result["backup_dir"] / "files" / Path(reference)
            backup_asset.write_text("TAMPERED", encoding="utf-8")
            restored, errors = main.restore_skin_backup(result["token"], app_dir)

            self.assertIsNone(restored)
            self.assertTrue(any(error["label"] == "백업 파일 변조됨" for error in errors))
            self.assertEqual(asset_path.read_text(encoding="utf-8"), "APPLIED")

    def test_apply_and_restore_round_trip_preserves_user_settings(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            app_dir = root / "app"
            reference = "skins/patches/demo.json"
            asset_path = app_dir / reference
            asset_path.parent.mkdir(parents=True)
            asset_path.write_text("ORIGINAL PATCH", encoding="utf-8")
            skin_path = app_dir / "launcher_skin.json"
            original_settings = {
                "schemaVersion": 1,
                "preset": "Arcade Dark",
                "patch_file": "skins/patches/old.json",
                "language": "en",
                "detail_panel_visible": False,
                "icon_only": True,
                "icon_size": 96,
            }
            skin_path.write_text(json.dumps(original_settings), encoding="utf-8")
            patch_document = {
                "schema": main.SKIN_PATCH_SCHEMA,
                "contract": {"schemaVersion": 1},
                "settings": {"preset": "Ocean Blue"},
                "assets": {},
                "palette": {},
                "ui": {},
            }
            bundle_path = root / "skin.zip"
            with zipfile.ZipFile(bundle_path, "w") as bundle:
                bundle.writestr(reference, json.dumps(patch_document))

            with zipfile.ZipFile(bundle_path) as bundle:
                applied = main.apply_validated_skin_bundle(
                    bundle,
                    {reference: reference},
                    {
                        "settings": {"preset": "Ocean Blue", "patch_file": reference},
                        "patch": {"path": reference},
                    },
                    patch_document,
                    app_dir,
                )

            applied_settings = json.loads(skin_path.read_text(encoding="utf-8"))
            self.assertEqual(applied_settings["patch_file"], reference)
            for key in main.SKIN_APPLY_PRESERVED_SETTING_KEYS:
                self.assertEqual(applied_settings[key], original_settings[key])

            restored, errors = main.restore_skin_backup(applied["token"], app_dir)

            self.assertEqual(errors, [])
            self.assertIsNotNone(restored)
            self.assertEqual(json.loads(skin_path.read_text(encoding="utf-8")), original_settings)
            self.assertEqual(asset_path.read_text(encoding="utf-8"), "ORIGINAL PATCH")


if __name__ == "__main__":
    unittest.main()
