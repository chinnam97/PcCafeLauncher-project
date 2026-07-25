from __future__ import annotations

import ctypes
from dataclasses import dataclass
import os
from pathlib import Path
import sys
from typing import Callable, Iterable, Sequence

import psutil


WINDOWS = sys.platform.startswith("win")
WM_CLOSE = 0x0010
PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STEAM_IGNORED_EXECUTABLE_NAMES = {
    "crashpad_handler.exe",
    "dxsetup.exe",
    "easyanticheat.exe",
    "easyanticheat_eos_setup.exe",
    "steam.exe",
    "steamerrorreporter.exe",
    "steamservice.exe",
    "steamwebhelper.exe",
    "unitycrashhandler32.exe",
    "unitycrashhandler64.exe",
    "unins000.exe",
    "vc_redist.x64.exe",
    "vc_redist.x86.exe",
}
STEAM_IGNORED_DIRECTORY_NAMES = {
    "_commonredist",
    "directx",
    "dotnet",
    "installer",
    "installers",
    "redist",
    "redistributable",
    "support",
    "vcredist",
}


@dataclass(frozen=True, slots=True)
class ProcessIdentity:
    pid: int
    create_time: float
    executable: str
    parent_pid: int = 0
    session_id: int | None = None
    command_line: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProcessSnapshotIndex:
    identities: tuple[ProcessIdentity, ...]
    by_executable: dict[str, tuple[ProcessIdentity, ...]]
    by_pid: dict[int, ProcessIdentity]
    identity_keys: frozenset[tuple[int, float, str, int | None]]
    session_verified: bool = True

    @classmethod
    def build(
        cls,
        identities: Iterable[ProcessIdentity],
        *,
        session_verified: bool = True,
    ) -> "ProcessSnapshotIndex":
        ordered = tuple(identities)
        grouped: dict[str, list[ProcessIdentity]] = {}
        for identity in ordered:
            grouped.setdefault(identity.executable, []).append(identity)
        return cls(
            identities=ordered,
            by_executable={key: tuple(values) for key, values in grouped.items()},
            by_pid={identity.pid: identity for identity in ordered},
            identity_keys=frozenset(identity_key(identity) for identity in ordered),
            session_verified=session_verified,
        )


@dataclass(frozen=True, slots=True)
class GracefulCloseResult:
    verified: tuple[ProcessIdentity, ...]
    signaled: tuple[ProcessIdentity, ...]
    rejected: tuple[ProcessIdentity, ...]
    errors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ForceTerminateResult:
    terminated: tuple[ProcessIdentity, ...]
    rejected: tuple[ProcessIdentity, ...]
    errors: tuple[str, ...]


def canonical_executable_path(value: str) -> str:
    raw = os.path.expandvars(os.path.expanduser(str(value or "").strip().strip('"')))
    if not raw:
        return ""
    try:
        normalized = os.path.realpath(os.path.abspath(raw))
    except (OSError, ValueError):
        normalized = raw
    normalized = os.path.normpath(normalized)
    if normalized.startswith("\\\\?\\UNC\\"):
        normalized = "\\\\" + normalized[8:]
    elif normalized.startswith("\\\\?\\"):
        normalized = normalized[4:]
    return os.path.normcase(normalized).casefold()


def process_session_id(pid: int) -> int | None:
    if pid <= 0:
        return None
    if WINDOWS:
        session_id = ctypes.c_uint32()
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        process_id_to_session_id = kernel32.ProcessIdToSessionId
        process_id_to_session_id.argtypes = (ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32))
        process_id_to_session_id.restype = ctypes.c_int
        if process_id_to_session_id(pid, ctypes.byref(session_id)):
            return int(session_id.value)
        return None
    try:
        return int(os.getsid(pid))
    except (AttributeError, OSError):
        return None


def current_session_id() -> int | None:
    return process_session_id(os.getpid())


def snapshot_processes(
    cancel_requested: Callable[[], bool] | None = None,
) -> tuple[ProcessIdentity, ...]:
    identities: list[ProcessIdentity] = []
    own_pid = os.getpid()
    own_session = current_session_id()
    if own_session is None:
        return ()
    should_cancel = cancel_requested or (lambda: False)
    attributes = ("pid", "ppid", "exe", "create_time", "cmdline")
    for process in psutil.process_iter(attributes):
        if should_cancel():
            return ()
        try:
            info = process.info
            pid = int(info.get("pid") or 0)
            if pid <= 4 or pid == own_pid:
                continue
            executable = canonical_executable_path(str(info.get("exe") or ""))
            create_time = float(info.get("create_time") or 0.0)
            if not executable or create_time <= 0:
                continue
            session_id = process_session_id(pid)
            if session_id is None or session_id != own_session:
                continue
            identities.append(
                ProcessIdentity(
                    pid=pid,
                    create_time=create_time,
                    executable=executable,
                    parent_pid=int(info.get("ppid") or 0),
                    session_id=session_id,
                    command_line=tuple(str(value) for value in (info.get("cmdline") or ())),
                )
            )
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError, TypeError, ValueError):
            continue
    identities.sort(key=lambda identity: (identity.executable, identity.create_time, identity.pid))
    return tuple(identities)


def snapshot_process_index(
    cancel_requested: Callable[[], bool] | None = None,
) -> ProcessSnapshotIndex:
    session_verified = current_session_id() is not None
    return ProcessSnapshotIndex.build(
        snapshot_processes(cancel_requested) if session_verified else (),
        session_verified=session_verified,
    )


def process_identity_for_pid(pid: int) -> ProcessIdentity | None:
    """Capture a verified identity for a process returned by a launch API."""
    own_session = current_session_id()
    if own_session is None or pid <= 4 or pid == os.getpid():
        return None
    try:
        process = psutil.Process(pid)
        info = process.as_dict(attrs=("pid", "ppid", "exe", "create_time", "cmdline"))
        executable = canonical_executable_path(str(info.get("exe") or ""))
        create_time = float(info.get("create_time") or 0.0)
        session_id = process_session_id(pid)
        if not executable or create_time <= 0 or session_id != own_session or not process.is_running():
            return None
        return ProcessIdentity(
            pid=pid,
            create_time=create_time,
            executable=executable,
            parent_pid=int(info.get("ppid") or 0),
            session_id=session_id,
            command_line=tuple(str(value) for value in (info.get("cmdline") or ())),
        )
    except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError, TypeError, ValueError):
        return None


def identity_key(identity: ProcessIdentity) -> tuple[int, float, str, int | None]:
    return (identity.pid, identity.create_time, identity.executable, identity.session_id)


def _verified_psutil_process(identity: ProcessIdentity) -> psutil.Process | None:
    if identity.pid <= 4 or identity.pid == os.getpid() or not identity.executable or identity.create_time <= 0:
        return None
    own_session = current_session_id()
    if own_session is None or identity.session_id is None or identity.session_id != own_session:
        return None
    try:
        process = psutil.Process(identity.pid)
        executable = canonical_executable_path(process.exe())
        create_time = float(process.create_time())
        command_line = tuple(str(value) for value in process.cmdline()) if identity.command_line else ()
        session_id = process_session_id(identity.pid)
        is_running = process.is_running()
    except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError, ValueError):
        return None
    if (
        executable == identity.executable
        and create_time == identity.create_time
        and session_id == identity.session_id
        and session_id == own_session
        and (not identity.command_line or command_line == identity.command_line)
        and is_running
    ):
        return process
    return None


def identity_is_current(identity: ProcessIdentity) -> bool:
    return _verified_psutil_process(identity) is not None


def filter_current_identities(identities: Iterable[ProcessIdentity]) -> tuple[ProcessIdentity, ...]:
    return tuple(identity for identity in identities if identity_is_current(identity))


def identity_in_snapshot(
    identity: ProcessIdentity,
    snapshot: Iterable[ProcessIdentity] | ProcessSnapshotIndex,
) -> bool:
    key = identity_key(identity)
    if isinstance(snapshot, ProcessSnapshotIndex):
        return key in snapshot.identity_keys
    return any(identity_key(candidate) == key for candidate in snapshot)


def match_executable(
    snapshot: Iterable[ProcessIdentity] | ProcessSnapshotIndex,
    executable: str,
) -> tuple[ProcessIdentity, ...]:
    target = canonical_executable_path(executable)
    if not target:
        return ()
    if isinstance(snapshot, ProcessSnapshotIndex):
        return snapshot.by_executable.get(target, ())
    return tuple(identity for identity in snapshot if identity.executable == target)


def match_process_descendants(
    snapshot: ProcessSnapshotIndex,
    anchors: Sequence[ProcessIdentity],
) -> tuple[ProcessIdentity, ...]:
    """Return only descendants whose parent chain is visible and verified.

    A launcher anchor is accepted only while its PID and creation time are still
    present in the same-session snapshot. This deliberately fails closed when a
    launcher has already exited or a PID has been reused.
    """
    if not snapshot.session_verified or not anchors:
        return ()
    anchor_keys = {identity_key(anchor) for anchor in anchors}
    matched_pids = {
        identity.pid
        for identity in snapshot.identities
        if identity_key(identity) in anchor_keys
    }
    if not matched_pids:
        return ()
    changed = True
    while changed:
        changed = False
        for identity in snapshot.identities:
            if identity.pid not in matched_pids and identity.parent_pid in matched_pids:
                matched_pids.add(identity.pid)
                changed = True
    return tuple(identity for identity in snapshot.identities if identity.pid in matched_pids)


def process_descendants(
    snapshot: Iterable[ProcessIdentity] | ProcessSnapshotIndex,
    roots: Iterable[ProcessIdentity],
) -> tuple[ProcessIdentity, ...]:
    """Return processes in the same snapshot descended from *roots*.

    Launchers commonly remain alive while handing off to a game executable.  Keeping
    the parent/child relationship lets the UI track that hand-off without matching
    unrelated processes by filename.  The snapshot is immutable, so this is safe to
    use for both status display and verified termination.
    """
    identities = snapshot.identities if isinstance(snapshot, ProcessSnapshotIndex) else tuple(snapshot)
    by_parent: dict[int, list[ProcessIdentity]] = {}
    for identity in identities:
        by_parent.setdefault(identity.parent_pid, []).append(identity)
    seen = {identity_key(identity) for identity in roots}
    queue = [identity.pid for identity in roots]
    result: list[ProcessIdentity] = []
    while queue:
        parent_pid = queue.pop(0)
        for child in by_parent.get(parent_pid, ()):
            key = identity_key(child)
            if key in seen:
                continue
            seen.add(key)
            result.append(child)
            queue.append(child.pid)
    return tuple(result)


def split_command_line_arguments(arguments: str) -> tuple[str, ...]:
    value = str(arguments or "").strip()
    if not value:
        return ()
    if not WINDOWS:
        import shlex

        try:
            return tuple(shlex.split(value))
        except ValueError:
            return ()

    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    command_line_to_argv = shell32.CommandLineToArgvW
    command_line_to_argv.argtypes = (ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int))
    command_line_to_argv.restype = ctypes.POINTER(ctypes.c_wchar_p)
    local_free = kernel32.LocalFree
    local_free.argtypes = (ctypes.c_void_p,)
    local_free.restype = ctypes.c_void_p
    count = ctypes.c_int()
    argv = command_line_to_argv(f"pccafe-placeholder.exe {value}", ctypes.byref(count))
    if not argv:
        return ()
    try:
        return tuple(argv[index] for index in range(1, count.value))
    finally:
        local_free(argv)


def command_line_matches_arguments(identity: ProcessIdentity, arguments: str) -> bool:
    expected = split_command_line_arguments(arguments)
    if not expected or len(identity.command_line) < len(expected) + 1:
        return False
    return identity.command_line[1 : len(expected) + 1] == expected


def path_is_within(candidate: str, directory: str) -> bool:
    candidate_path = canonical_executable_path(candidate)
    directory_path = canonical_executable_path(directory)
    if not candidate_path or not directory_path or candidate_path == directory_path:
        return False
    prefix = directory_path.rstrip("\\/") + os.sep
    return candidate_path.startswith(prefix)


def canonical_steam_install_directory(install_directory: str) -> str:
    install_path = canonical_executable_path(install_directory)
    if not install_path:
        return ""
    parts = Path(install_path).parts
    if (
        len(parts) < 3
        or parts[-3].casefold() != "steamapps"
        or parts[-2].casefold() != "common"
        or parts[-1].strip().casefold() in {"", ".", ".."}
    ):
        return ""
    return install_path


def _canonical_path_is_within(candidate_path: str, directory_path: str) -> bool:
    if not candidate_path or not directory_path or candidate_path == directory_path:
        return False
    return candidate_path.startswith(directory_path.rstrip("\\/") + os.sep)


def _is_safe_canonical_steam_process_path(candidate_path: str, install_path: str) -> bool:
    if not _canonical_path_is_within(candidate_path, install_path):
        return False
    candidate = Path(candidate_path)
    if candidate.name.casefold() in STEAM_IGNORED_EXECUTABLE_NAMES:
        return False
    try:
        relative_parts = Path(candidate_path).relative_to(Path(install_path)).parts[:-1]
    except (OSError, ValueError):
        return False
    return not any(part.casefold() in STEAM_IGNORED_DIRECTORY_NAMES for part in relative_parts)


def is_safe_steam_process_path(executable: str, install_directory: str) -> bool:
    candidate_path = canonical_executable_path(executable)
    install_path = canonical_steam_install_directory(install_directory)
    return _is_safe_canonical_steam_process_path(candidate_path, install_path)


def match_steam_install_directory(
    snapshot: Iterable[ProcessIdentity] | ProcessSnapshotIndex,
    install_directory: str,
) -> tuple[ProcessIdentity, ...]:
    install_path = canonical_steam_install_directory(install_directory)
    if not install_path:
        return ()
    identities = snapshot.identities if isinstance(snapshot, ProcessSnapshotIndex) else snapshot
    return tuple(
        identity
        for identity in identities
        if _is_safe_canonical_steam_process_path(identity.executable, install_path)
    )


def _verified_identities(identities: Sequence[ProcessIdentity]) -> tuple[ProcessIdentity, ...]:
    seen: set[tuple[int, float, str, int | None]] = set()
    verified: list[ProcessIdentity] = []
    for identity in identities:
        key = identity_key(identity)
        if key in seen:
            continue
        seen.add(key)
        if identity_is_current(identity):
            verified.append(identity)
    return tuple(verified)


def _windows_close_handle(handle: int) -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = (ctypes.c_void_p,)
    close_handle.restype = ctypes.c_int
    close_handle(handle)


def _windows_open_verified_handle(
    identity: ProcessIdentity,
    access: int,
) -> tuple[int | None, str]:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    open_process = kernel32.OpenProcess
    open_process.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
    open_process.restype = ctypes.c_void_p
    ctypes.set_last_error(0)
    handle = open_process(access | PROCESS_QUERY_LIMITED_INFORMATION, False, identity.pid)
    if not handle:
        error_code = ctypes.get_last_error()
        return None, f"PID {identity.pid}: OpenProcess failed ({error_code})"
    handle_value = int(handle)
    if not identity_is_current(identity):
        _windows_close_handle(handle_value)
        return None, ""
    return handle_value, ""


def request_graceful_close(identities: Sequence[ProcessIdentity]) -> GracefulCloseResult:
    if not WINDOWS:
        verified = _verified_identities(identities)
        rejected = tuple(identity for identity in identities if identity not in verified)
        return GracefulCloseResult(verified, (), rejected, ("Graceful window close is only supported on Windows.",))

    verified_list: list[ProcessIdentity] = []
    rejected_list: list[ProcessIdentity] = []
    errors: list[str] = []
    handles: dict[int, int] = {}
    seen: set[tuple[int, float, str, int | None]] = set()
    for identity in identities:
        key = identity_key(identity)
        if key in seen:
            continue
        seen.add(key)
        handle, error = _windows_open_verified_handle(identity, PROCESS_QUERY_LIMITED_INFORMATION)
        if handle is None:
            if error:
                errors.append(error)
            else:
                rejected_list.append(identity)
            continue
        verified_list.append(identity)
        handles[identity.pid] = handle
    verified = tuple(verified_list)
    rejected = tuple(rejected_list)
    if not verified:
        return GracefulCloseResult((), (), rejected, tuple(errors))

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    get_window_process_id = user32.GetWindowThreadProcessId
    get_window_process_id.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32))
    get_window_process_id.restype = ctypes.c_uint32
    post_message = user32.PostMessageW
    post_message.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p)
    post_message.restype = ctypes.c_int
    enum_windows = user32.EnumWindows
    enum_windows.restype = ctypes.c_int

    targets = {identity.pid: identity for identity in verified}
    signaled_pids: set[int] = set()
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)

    @callback_type
    def callback(window_handle: int, _lparam: int) -> int:
        pid = ctypes.c_uint32()
        get_window_process_id(window_handle, ctypes.byref(pid))
        target_pid = int(pid.value)
        if target_pid not in targets:
            return 1
        ctypes.set_last_error(0)
        if post_message(window_handle, WM_CLOSE, None, None):
            signaled_pids.add(target_pid)
        else:
            error_code = ctypes.get_last_error()
            if error_code:
                errors.append(f"PID {target_pid}: WM_CLOSE failed ({error_code})")
        return 1

    try:
        enum_windows.argtypes = (callback_type, ctypes.c_void_p)
        ctypes.set_last_error(0)
        if not enum_windows(callback, None):
            error_code = ctypes.get_last_error()
            if error_code:
                errors.append(f"EnumWindows failed ({error_code})")
        signaled = tuple(identity for identity in verified if identity.pid in signaled_pids)
        return GracefulCloseResult(verified, signaled, rejected, tuple(errors))
    finally:
        for handle in handles.values():
            _windows_close_handle(handle)


def force_terminate_verified(identities: Sequence[ProcessIdentity]) -> ForceTerminateResult:
    terminated: list[ProcessIdentity] = []
    rejected: list[ProcessIdentity] = []
    errors: list[str] = []
    seen: set[tuple[int, float, str, int | None]] = set()
    for identity in identities:
        key = identity_key(identity)
        if key in seen:
            continue
        seen.add(key)
        if WINDOWS:
            handle, error = _windows_open_verified_handle(identity, PROCESS_TERMINATE)
            if handle is None:
                if error:
                    errors.append(error)
                else:
                    rejected.append(identity)
                continue
            try:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                terminate_process = kernel32.TerminateProcess
                terminate_process.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
                terminate_process.restype = ctypes.c_int
                ctypes.set_last_error(0)
                if terminate_process(handle, 1):
                    terminated.append(identity)
                else:
                    errors.append(f"PID {identity.pid}: TerminateProcess failed ({ctypes.get_last_error()})")
            finally:
                _windows_close_handle(handle)
            continue

        process = _verified_psutil_process(identity)
        if process is None:
            rejected.append(identity)
            continue
        try:
            process.kill()
            terminated.append(identity)
        except psutil.NoSuchProcess:
            rejected.append(identity)
        except psutil.AccessDenied:
            errors.append(f"PID {identity.pid}: access denied")
        except (OSError, psutil.Error) as exc:
            errors.append(f"PID {identity.pid}: {exc}")
    return ForceTerminateResult(tuple(terminated), tuple(rejected), tuple(errors))
