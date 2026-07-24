import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

import main


class MainWindowLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def create_window(self, root: Path) -> main.MainWindow:
        with (
            patch.object(main, "DATA_PATH", root / "launcher_apps.json"),
            patch.object(main, "SKIN_PATH", root / "launcher_skin.json"),
            patch.object(main.QSystemTrayIcon, "isSystemTrayAvailable", return_value=False),
        ):
            return main.MainWindow()

    def flush_deferred_deletes(self) -> None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def test_rejected_skin_dialogs_are_deleted(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            baseline = len(window.findChildren(main.SkinDialog))

            with patch.object(main.SkinDialog, "exec", return_value=main.QDialog.DialogCode.Rejected):
                for _ in range(5):
                    window.open_skin_dialog()
            self.flush_deferred_deletes()

            self.assertEqual(len(window.findChildren(main.SkinDialog)), baseline)
            window.deleteLater()
            self.flush_deferred_deletes()

    def test_duplicate_instance_message_is_deleted_after_close(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            baseline = len(window.findChildren(main.QMessageBox))

            for _ in range(5):
                window.handle_duplicate_instance_activation()
                box = window.duplicate_instance_box
                self.assertIsNotNone(box)
                box.done(0)
                self.flush_deferred_deletes()

            self.assertEqual(len(window.findChildren(main.QMessageBox)), baseline)
            window.deleteLater()
            self.flush_deferred_deletes()

    def test_close_during_steam_scan_is_deferred_without_blocking_wait(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            thread = MagicMock()
            thread.isRunning.return_value = True
            window.steam_import_thread = thread
            event = MagicMock()

            window.closeEvent(event)

            thread.requestInterruption.assert_called_once_with()
            thread.quit.assert_called_once_with()
            self.assertTrue(window._close_after_steam_import)
            event.ignore.assert_called_once_with()
            window.steam_import_thread = None
            window.deleteLater()
            self.flush_deferred_deletes()


if __name__ == "__main__":
    unittest.main()
