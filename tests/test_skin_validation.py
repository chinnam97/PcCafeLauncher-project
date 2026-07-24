import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

import main


def valid_skin_documents() -> tuple[dict, dict]:
    patch_path = "skins/patches/demo.json"
    manifest = {
        "schema": main.SKIN_BUNDLE_SCHEMA,
        "contract": {"schemaVersion": main.LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION},
        "settings": {"preset": "Arcade Dark", "patch_file": patch_path},
        "patch": {"path": patch_path, "schema": main.SKIN_PATCH_SCHEMA},
        "assets": {"files": {}, "required": [], "optional": []},
    }
    patch = {
        "schema": main.SKIN_PATCH_SCHEMA,
        "contract": {"schemaVersion": main.LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION},
        "settings": {},
        "palette": {},
        "ui": {},
        "assets": {},
    }
    return manifest, patch


def validate_bundle(manifest: dict, patch: dict, extra_files: dict[str, str] | None = None):
    with TemporaryDirectory() as temp_dir:
        bundle_path = Path(temp_dir) / "skin.zip"
        patch_path = manifest["patch"]["path"]
        with zipfile.ZipFile(bundle_path, "w") as bundle:
            bundle.writestr("skin_manifest.json", json.dumps(manifest))
            bundle.writestr(patch_path, json.dumps(patch))
            for path, contents in (extra_files or {}).items():
                bundle.writestr(path, contents)
        errors: list[dict[str, str]] = []
        warnings: list[dict[str, str]] = []
        with zipfile.ZipFile(bundle_path) as bundle:
            result = main.validate_skin_bundle_archive(bundle, errors, warnings)
        return result, errors, warnings


class SkinBundleValidationTests(unittest.TestCase):
    def test_valid_minimal_bundle_is_ready(self) -> None:
        manifest, patch = valid_skin_documents()

        _result, errors, _warnings = validate_bundle(manifest, patch)

        self.assertEqual(errors, [])

    def test_missing_manifest_background_is_blocked_during_dry_run(self) -> None:
        manifest, patch = valid_skin_documents()
        manifest["settings"]["background_image"] = "skins/demo/background.png"

        _result, errors, _warnings = validate_bundle(manifest, patch)

        self.assertTrue(any(error["field"] == "skins/demo/background.png" for error in errors))

    def test_incompatible_minimum_launcher_version_is_blocked(self) -> None:
        manifest, patch = valid_skin_documents()
        manifest["compatibility"] = {"launcher": {"minVersion": "99.0.0"}}

        _result, errors, _warnings = validate_bundle(manifest, patch)

        self.assertTrue(any(error["field"].endswith("minVersion") for error in errors))

    def test_required_asset_without_file_mapping_is_blocked(self) -> None:
        manifest, patch = valid_skin_documents()
        manifest["assets"]["required"] = ["background"]

        _result, errors, _warnings = validate_bundle(manifest, patch)

        self.assertTrue(any("필수 자산 매핑 누락" == error["label"] for error in errors))

    def test_missing_optional_manifest_asset_is_allowed(self) -> None:
        manifest, patch = valid_skin_documents()
        manifest["assets"]["files"] = {"optional_frame": "skins/demo/optional.png"}
        manifest["assets"]["optional"] = ["optional_frame"]

        _result, errors, _warnings = validate_bundle(manifest, patch)

        self.assertEqual(errors, [])

    def test_windows_unsafe_member_names_are_rejected(self) -> None:
        for unsafe in (
            "skins/demo/file.txt:stream",
            "skins/demo/CON.png",
            "skins/demo/name.",
            "skins/demo/bad?.png",
            "skins/demo/bad*.png",
            "skins/demo/bad|.png",
            "skins/demo/bad<.png",
            "skins/demo/bad>.png",
            'skins/demo/bad".png',
        ):
            with self.subTest(unsafe=unsafe):
                errors: list[dict[str, str]] = []
                self.assertEqual(main.safe_zip_member_name(unsafe, field="path", errors=errors), "")
                self.assertTrue(errors)

    def test_manifest_validation_does_not_mutate_input(self) -> None:
        manifest, patch = valid_skin_documents()
        original = copy.deepcopy(manifest)

        validate_bundle(manifest, patch)

        self.assertEqual(manifest, original)


if __name__ == "__main__":
    unittest.main()
