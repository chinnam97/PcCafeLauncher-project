from concurrent.futures import Future
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox

import main


class ProcessUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def create_window(self, root: Path) -> main.MainWindow:
        with (
            patch.object(main, "DATA_PATH", root / "launcher_apps.json"),
            patch.object(main, "SKIN_PATH", root / "launcher_skin.json"),
            patch.object(main.QSystemTrayIcon, "isSystemTrayAvailable", return_value=False),
            patch.object(main.MainWindow, "request_process_scan", return_value=None),
        ):
            return main.MainWindow()

    def destroy_window(self, window: main.MainWindow) -> None:
        window.process_status_timer.stop()
        window._process_monitor_closed = True
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    @staticmethod
    def fake_identity(pid: int = 100) -> main.ProcessIdentity:
        return main.ProcessIdentity(
            pid=pid,
            create_time=1.0,
            executable=main.canonical_executable_path("C:/Apps/example.exe"),
            session_id=1,
        )

    def add_item(self, window: main.MainWindow, *, allow_multiple: bool = False) -> main.LauncherItem:
        item = main.LauncherItem(
            id="item-1",
            name="Example",
            path="C:/Apps/example.exe",
            allow_multiple_instances=allow_multiple,
        )
        window.store.items = [item]
        window.store.rebuild_index()
        window.refresh_categories()
        window.refresh_list()
        window.select_item(item.id)
        return item

    def test_running_selection_changes_run_button_to_close(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            identity = self.fake_identity()
            window.process_states[item.id] = main.ItemProcessState((identity,), True)
            window.update_visible_item_runtime(item)
            window.update_launch_controls(item)

            self.assertEqual(window.run_button.text(), window.t("terminate"))
            self.assertTrue(window.list_items_by_id[item.id].data(main.RUNNING_ROLE))
            self.assertTrue(window.list_items_by_id[item.id].data(main.LAUNCH_BLOCKED_ROLE))
            self.destroy_window(window)

    def test_multiple_launch_item_keeps_icon_active_while_button_is_close(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window, allow_multiple=True)
            window.process_states[item.id] = main.ItemProcessState((self.fake_identity(),), True)
            window.update_visible_item_runtime(item)
            window.update_launch_controls(item)

            self.assertEqual(window.run_button.text(), window.t("terminate"))
            self.assertFalse(window.list_items_by_id[item.id].data(main.LAUNCH_BLOCKED_ROLE))
            self.destroy_window(window)

    def test_normal_close_button_only_requests_graceful_close(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            identity = self.fake_identity()
            window.process_states[item.id] = main.ItemProcessState((identity,), True)
            window.process_snapshot = main.ProcessSnapshotIndex.build((identity,))
            result = main.GracefulCloseResult((identity,), (identity,), (), ())

            with (
                patch.object(main.QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes),
                patch.object(main, "request_graceful_close", return_value=result) as graceful,
                patch.object(main, "force_terminate_verified") as force,
            ):
                window.activate_selected()

            graceful.assert_called_once_with((identity,))
            force.assert_not_called()
            self.assertIn(item.id, window.pending_closes)
            self.destroy_window(window)

    def test_stale_process_state_is_not_used_after_target_path_changes(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            old_identity = self.fake_identity()
            window.process_states[item.id] = main.ItemProcessState((old_identity,), True)
            window.process_snapshot = main.ProcessSnapshotIndex.build((old_identity,))
            item.path = "C:/Apps/replacement.exe"

            with (
                patch.object(main.QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes),
                patch.object(main, "request_graceful_close") as graceful,
                patch.object(main, "force_terminate_verified") as force,
            ):
                window.activate_selected()
                window.force_terminate_item(item.id)

            graceful.assert_not_called()
            force.assert_not_called()
            self.assertFalse(window.runtime_state_for_item(item).running)
            self.destroy_window(window)

    def test_close_timeout_never_escalates_to_force_stop_automatically(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            identity = self.fake_identity()
            window.process_states[item.id] = main.ItemProcessState((identity,), True)
            window.process_snapshot = (identity,)
            window.pending_closes[item.id] = main.PendingClose((identity,), 0.0)

            with patch.object(main, "force_terminate_verified") as force:
                window.update_runtime_process_states()

            force.assert_not_called()
            self.assertNotIn(item.id, window.pending_closes)
            self.assertEqual(window.run_button.text(), window.t("terminate"))
            self.destroy_window(window)

    def test_running_single_launch_is_blocked_but_multiple_launch_is_allowed(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            identity = self.fake_identity()
            window.process_states[item.id] = main.ItemProcessState((identity,), True)

            with patch.object(main, "shell_execute") as execute:
                window.launch_item(item)
                execute.assert_not_called()

                item.allow_multiple_instances = True
                with (
                    patch.object(main.Path, "exists", return_value=True),
                    patch.object(window, "request_process_scan"),
                ):
                    window.launch_item(item)
                execute.assert_called_once()

            self.destroy_window(window)

    def test_force_stop_exists_only_in_running_context_menu(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)

            stopped_menu = QMenu()
            window.add_process_context_actions(stopped_menu, item)
            stopped_labels = [action.text() for action in stopped_menu.actions()]
            self.assertNotIn(window.t("force_terminate"), stopped_labels)

            window.process_states[item.id] = main.ItemProcessState((self.fake_identity(),), True)
            running_menu = QMenu()
            window.add_process_context_actions(running_menu, item)
            running_labels = [action.text() for action in running_menu.actions()]
            self.assertIn(window.t("terminate"), running_labels)
            self.assertIn(window.t("force_terminate"), running_labels)

            stopped_menu.deleteLater()
            running_menu.deleteLater()
            self.destroy_window(window)

    def test_single_launch_uses_one_fresh_check_for_repeated_clicks(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            future: Future[main.ProcessScanResult] = Future()

            with (
                patch.object(main.Path, "exists", return_value=True),
                patch.object(main, "submit_daemon_future", return_value=future) as submit,
                patch.object(main, "shell_execute") as execute,
                patch.object(window, "request_process_scan"),
            ):
                window.launch_item(item)
                window.launch_item(item)
                pending = window.pending_launch_checks[item.id]
                snapshot = main.ProcessSnapshotIndex.build(())
                future.set_result(
                    main.ProcessScanResult(
                        generation=pending.generation,
                        completed_at=time.monotonic(),
                        snapshot=snapshot,
                        states={item.id: main.item_process_state(item, snapshot)},
                        fingerprints={item.id: main.item_process_fingerprint(item)},
                    )
                )
                window.poll_single_launch_check(item.id, pending.generation)

            submit.assert_called_once()
            execute.assert_called_once()
            self.assertNotIn(item.id, window.pending_launch_checks)
            self.destroy_window(window)

    def test_single_launch_preflight_blocks_a_freshly_running_process(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            identity = self.fake_identity()
            future: Future[main.ProcessScanResult] = Future()

            with (
                patch.object(main.Path, "exists", return_value=True),
                patch.object(main, "submit_daemon_future", return_value=future),
                patch.object(main, "shell_execute") as execute,
            ):
                window.launch_item(item)
                pending = window.pending_launch_checks[item.id]
                snapshot = main.ProcessSnapshotIndex.build((identity,))
                future.set_result(
                    main.ProcessScanResult(
                        generation=pending.generation,
                        completed_at=time.monotonic(),
                        snapshot=snapshot,
                        states={item.id: main.item_process_state(item, snapshot)},
                        fingerprints={item.id: main.item_process_fingerprint(item)},
                    )
                )
                window.poll_single_launch_check(item.id, pending.generation)

            execute.assert_not_called()
            self.assertTrue(window.runtime_state_for_item(item).running)
            self.assertEqual(window.run_button.text(), window.t("terminate"))
            self.destroy_window(window)

    def test_preflight_does_not_launch_an_item_changed_while_checking(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            future: Future[main.ProcessScanResult] = Future()

            with (
                patch.object(main.Path, "exists", return_value=True),
                patch.object(main, "submit_daemon_future", return_value=future),
                patch.object(main, "shell_execute") as execute,
            ):
                window.launch_item(item)
                pending = window.pending_launch_checks[item.id]
                original = main.LauncherItem(**item.__dict__)
                item.path = "C:/Apps/changed.exe"
                snapshot = main.ProcessSnapshotIndex.build(())
                future.set_result(
                    main.ProcessScanResult(
                        generation=pending.generation,
                        completed_at=time.monotonic(),
                        snapshot=snapshot,
                        states={item.id: main.item_process_state(original, snapshot)},
                        fingerprints={item.id: main.item_process_fingerprint(original)},
                    )
                )
                window.poll_single_launch_check(item.id, pending.generation)

            execute.assert_not_called()
            self.assertNotIn(item.id, window.pending_launch_checks)
            self.destroy_window(window)

    def test_older_scan_result_never_overwrites_newer_running_state(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window)
            identity = self.fake_identity()
            fingerprint = {item.id: main.item_process_fingerprint(item)}
            running_snapshot = main.ProcessSnapshotIndex.build((identity,))
            stopped_snapshot = main.ProcessSnapshotIndex.build(())
            window.apply_process_scan_result(
                main.ProcessScanResult(
                    2,
                    20.0,
                    running_snapshot,
                    {item.id: main.item_process_state(item, running_snapshot)},
                    fingerprint,
                )
            )
            window.apply_process_scan_result(
                main.ProcessScanResult(
                    1,
                    10.0,
                    stopped_snapshot,
                    {item.id: main.item_process_state(item, stopped_snapshot)},
                    fingerprint,
                )
            )

            self.assertTrue(window.runtime_state_for_item(item).running)
            self.destroy_window(window)

    def test_steam_launch_never_shows_automatic_login_advice(self) -> None:
        with TemporaryDirectory() as temp_dir:
            window = self.create_window(Path(temp_dir))
            item = self.add_item(window, allow_multiple=True)
            item.path = "steam://rungameid/123"

            with (
                patch.object(main, "steam_login_needs_attention", return_value=True),
                patch.object(main.QMessageBox, "information") as information,
                patch.object(main, "shell_execute") as execute,
            ):
                window.launch_item(item)

            execute.assert_called_once()
            information.assert_not_called()
            self.destroy_window(window)


class MultipleLaunchPolicyTests(unittest.TestCase):
    def test_missing_policy_is_inferred_for_browser_and_game(self) -> None:
        browser = main.LauncherItem.from_dict({"name": "Browser", "path": "C:/Browser/chrome.exe"})
        game = main.LauncherItem.from_dict({"name": "Game", "path": "C:/Game/game.exe"})

        self.assertTrue(browser.allow_multiple_instances)
        self.assertFalse(game.allow_multiple_instances)


if __name__ == "__main__":
    unittest.main()
