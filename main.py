from __future__ import annotations

import ctypes
from concurrent.futures import Future
import csv
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
from threading import Event, Thread
import time
import uuid
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QFileInfo,
    QObject,
    QPoint,
    QPointF,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QRect,
    QSignalBlocker,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QAction, QBitmap, QColor, QDesktopServices, QFont, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFileIconProvider,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QSystemTrayIcon,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from process_control import (
    ForceTerminateResult,
    GracefulCloseResult,
    ProcessIdentity,
    ProcessSnapshotIndex,
    canonical_executable_path,
    canonical_steam_install_directory,
    command_line_matches_arguments,
    force_terminate_verified,
    identity_in_snapshot,
    match_executable,
    process_descendants,
    match_steam_install_directory,
    request_graceful_close,
    snapshot_process_index,
)

try:
    import winreg
except ImportError:
    winreg = None


APP_TITLE = "PC Cafe Launcher"
APP_DISPLAY_TITLE = "PcCafeLauncher"
APP_VERSION = "1.1.1"
SINGLE_INSTANCE_SERVER_NAME = "pc-cafe-launcher-single-instance"
SINGLE_INSTANCE_ACTIVATE_TOKEN = b"activate"
SINGLE_INSTANCE_ACTIVATE_MESSAGE = SINGLE_INSTANCE_ACTIVATE_TOKEN + b"\n"
FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
DATA_PATH = APP_DIR / "launcher_apps.json"
SKIN_PATH = APP_DIR / "launcher_skin.json"
SCHEMA_VERSION_KEY = "schemaVersion"
APP_LIST_SCHEMA_VERSION = 1
SKIN_SETTINGS_SCHEMA_VERSION = 1
SKIN_BUNDLE_SCHEMA = "pc-cafe-launcher-skin-bundle/v1"
SKIN_PATCH_SCHEMA = "pc-cafe-launcher-skin-patch/v1"
DIRECT_APPLY_SCHEMA = "pc-cafe-launcher-direct-apply/v1"
LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION = 1
SKIN_BUNDLE_MAX_MEMBERS = 128
SKIN_BUNDLE_MAX_MEMBER_BYTES = 16 * 1024 * 1024
SKIN_BUNDLE_MAX_TOTAL_BYTES = 80 * 1024 * 1024
SKIN_BUNDLE_MAX_JSON_BYTES = 1024 * 1024
SKIN_BUNDLE_MAX_MEMBER_NAME_LENGTH = 180
SKIN_BUNDLE_MAX_MEMBER_DEPTH = 6
SKIN_BUNDLE_MAX_COMPRESSION_RATIO = 200
SKIN_APPLY_BACKUP_DIR_NAME = "skin_backups"
SKIN_APPLY_BACKUP_RETENTION = 20
SKIN_APPLY_BACKUP_TOKEN_RE = re.compile(r"^\d{8}_\d{6}_[0-9a-f]{8}$")
SKIN_APPLY_PRESERVED_SETTING_KEYS = ("language", "detail_panel_visible", "icon_only", "icon_size")
SKIN_OPERATION_LOCK_NAME = ".skin_apply_restore.lock"
SKIN_OPERATION_LOCK_STALE_SECONDS = 30 * 60
WINDOWS_RESERVED_FILE_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}
SKIN_BUNDLE_ASSET_KEYS = (
    "background",
    "main_frame",
    "detail_frame",
    "button",
    "button_hover",
    "button_pressed",
    "input",
    "input_focus",
    "list_selection",
)
STARTUP_SCRIPT_NAME = "PC Cafe Launcher Startup.vbs"
APP_ICON_CANDIDATES = [
    APP_DIR / "launcher_icon.ico",
    APP_DIR / "launcher_icon.png",
    APP_DIR / "launcher_icon.jpg",
    APP_DIR / "launcher_icon.jpeg",
    APP_DIR / "launcher_icon.bmp",
    APP_DIR / "launcher_icon.webp",
    RESOURCE_DIR / "launcher_icon.ico",
    RESOURCE_DIR / "launcher_icon.png",
]
STEAM_BADGE_CANDIDATES = [
    APP_DIR / "steam_badge.png",
    RESOURCE_DIR / "steam_badge.png",
]
WINDOWS = sys.platform.startswith("win")
SUPPORTED_LANGUAGES = {"ko": "한국어", "en": "English"}
DEFAULT_LANGUAGE = "ko"
ICON_SIZE_STEPS = [16, 32, 48, 96, 256]
DEFAULT_ICON_SIZE = 48
DEFAULT_ADVANCED_WINDOW_WIDTH = 1344
DEFAULT_EASY_WINDOW_WIDTH = 960
DEFAULT_WINDOW_HEIGHT = 756
DEFAULT_WINDOW_CORNER_RADIUS = 18
TOOLBAR_ICON_SIZE = 26
ACTION_ICON_SIZE = 24
DETAIL_ACTION_ICON_SIZE = 26
ICON_SIZE_BADGE_ICON_SIZE = 32
STANDARD_FALLBACK_ICON_SIZE = ACTION_ICON_SIZE
DETAIL_MODE_ANIMATION_MS = 320
MODE_REVEAL_ANIMATION_MS = 140
ICON_CACHE_LIMIT = 512
BUTTON_ICON_CACHE_LIMIT = 256
FALLBACK_ICON_CACHE_LIMIT = 128
STATUS_DISPLAY_KEYS = ("search", "category", "selected", "icon_size")
FAVORITE_ROLE = Qt.ItemDataRole.UserRole + 1
STEAM_ROLE = Qt.ItemDataRole.UserRole + 2
ADD_ACTION_ROLE = Qt.ItemDataRole.UserRole + 3
RUNNING_ROLE = Qt.ItemDataRole.UserRole + 4
LAUNCH_BLOCKED_ROLE = Qt.ItemDataRole.UserRole + 5
PROCESS_SCAN_INTERVAL_MS = 1500
PROCESS_CLOSE_GRACE_SECONDS = 5.0
DIRECT_LAUNCH_PENDING_SECONDS = 8.0
STEAM_LAUNCH_PENDING_SECONDS = 20.0
BROWSER_EXECUTABLE_NAMES = {
    "arc.exe",
    "brave.exe",
    "chrome.exe",
    "firefox.exe",
    "floorp.exe",
    "iexplore.exe",
    "msedge.exe",
    "opera.exe",
    "vivaldi.exe",
    "waterfox.exe",
    "whale.exe",
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "search": "Search",
        "search_placeholder": "Search name, path, or category",
        "edit": "Edit",
        "skin": "Skin",
        "close": "Close",
        "close_options_title": "Close options",
        "close_options_message": "Do you want to exit the program?",
        "close_minimize": "Minimize",
        "close_exit": "Exit",
        "tray_restore": "Open launcher",
        "tray_exit": "Exit",
        "tray_tooltip": "PC Cafe Launcher is running in the background.",
        "duplicate_instance_title": "Already running",
        "duplicate_instance_message": "PC Cafe Launcher is already running.",
        "mode_easy": "Easy",
        "mode_advanced": "Advanced",
        "icon_only_mode": "Icon-only mode",
        "icon_only_exit": "Normal screen",
        "icon_only_restore_tooltip": "Return to the normal launcher screen.",
        "hide_details": "Advanced",
        "show_details": "Easy",
        "add_program": "Add program or shortcut",
        "add_uri": "Add URI",
        "import_steam": "Import installed Steam games",
        "steam_status": "Check Steam login status",
        "remove_selected": "Remove selected",
        "startup": "Run at Windows startup",
        "language": "Language",
        "selected_item": "Selected Item",
        "name": "Name",
        "target_path": "Executable path or link",
        "shortcut_path": "Shortcut path (.lnk)",
        "arguments": "Arguments",
        "working_folder": "Working folder",
        "icon_source": "Icon source",
        "category": "Category",
        "favorite": "Favorite",
        "allow_multiple_instances": "Allow multiple launches",
        "allow_multiple_instances_hint": "Keep launch actions enabled while this program is already running.",
        "save": "Save",
        "run": "Run",
        "terminate": "Close",
        "force_terminate": "Force stop",
        "terminating": "Closing...",
        "launch_checking": "Checking...",
        "remove": "Remove",
        "location": "Location",
        "hint": "Double-click an icon or use the current action button for the selected item.",
        "icon_size_decrease": "Smaller icons",
        "icon_size_increase": "Larger icons",
        "icon_size_decrease_short": "Smaller icons",
        "icon_size_increase_short": "Larger icons",
        "filter_all": "All",
        "filter_favorites": "Favorites",
        "status_ready": "Ready",
        "status_display_prefix": "Status: {message}",
        "status_title_search": "Search",
        "status_title_category": "Category",
        "status_title_selected": "Selected",
        "status_title_icon_size": "Icon",
        "status_value_none": "None",
        "status_value_selected_none": "No selection",
        "status_icon_current": "{size}px",
        "status_icon_min": "{size}px Min",
        "status_icon_max": "{size}px Max",
        "status_skin_saved": "Skin saved",
        "status_detail_panel_hidden": "Easy mode",
        "status_detail_panel_shown": "Advanced mode",
        "status_icon_only_on": "Icon-only mode. Shortcuts can only be launched.",
        "status_icon_only_off": "Normal launcher screen restored.",
        "status_startup": "Windows startup {state}",
        "state_enabled": "enabled",
        "state_disabled": "disabled",
        "status_showing": "Showing {shown} / {total}",
        "status_selected": "Selected: {name}",
        "status_added_count": "Added {count} item(s)",
        "status_added": "Added: {name}",
        "status_imported": "Imported {count} Steam game(s)",
        "status_steam_import_scanning": "Scanning Steam library...",
        "steam_import_loading": "Loading Steam library...",
        "status_saved": "Saved: {name}",
        "status_favorite_added": "Added to favorites: {name}",
        "status_favorite_removed": "Removed from favorites: {name}",
        "status_launched": "Launched: {name}",
        "status_running": "Running: {name} ({count} process(es))",
        "status_launch_blocked": "{name} is already running. Multiple launches are disabled.",
        "status_launch_checking": "Checking whether {name} is already running...",
        "status_launch_check_failed": "Could not safely check whether {name} is already running.",
        "status_terminating": "Close requested: {name}",
        "status_terminated": "Closed: {name}",
        "status_terminate_pending": "{name} did not close yet. Use Force stop from the right-click menu if needed.",
        "status_force_terminated": "Force-stopped: {name}",
        "status_language": "Language changed: {language_name}",
        "status_icon_size": "Icon size: {size}px",
        "add_uri_title": "Add URI",
        "uri_placeholder": "steam://rungameid/000000 or another URI",
        "missing_value_title": "Missing value",
        "missing_uri_message": "Name and URI are required.",
        "invalid_uri_title": "Invalid URI",
        "invalid_uri_message": "Enter a URI such as steam://rungameid/000000.",
        "skin_title": "Skin",
        "fixed_skin_warning_title": "Fixed window size",
        "fixed_skin_warning_message": (
            "Image or patch-based skins use a fixed window size to keep the layout aligned.\n\n"
            "Advanced mode: {advanced_width} x {height}\n"
            "Easy mode: {easy_width} x {height}\n\n"
            "Apply this skin?"
        ),
        "choose": "Choose",
        "browse": "Browse",
        "clear": "Clear",
        "preset": "Preset",
        "accent": "Accent",
        "font_color": "Font color",
        "background_image": "Background image",
        "skin_basic_section": "Basic skin",
        "skin_background_section": "Background image",
        "skin_profile_section": "Skin profile",
        "skin_profile": "Profile",
        "skin_profile_none": "None / custom",
        "skin_profile_description_empty": "Choose an installed skin profile or keep a custom color/background setup.",
        "skin_preview_section": "Preview",
        "skin_preview_list": "Icon list",
        "skin_preview_detail": "Selected item",
        "skin_preview_button": "Run",
        "skin_background_notice": "Image backgrounds may use a fixed window size to keep the UI aligned.",
        "patch_file": "Patch file",
        "image_overlay": "Image dark overlay",
        "panel_opacity": "Panel opacity",
        "border_opacity": "Border opacity",
        "ok": "OK",
        "cancel": "Cancel",
        "choose_accent_title": "Choose accent color",
        "choose_font_color_title": "Choose font color",
        "choose_background_title": "Choose background image",
        "choose_patch_title": "Choose skin patch",
        "image_filter": "Images (*.png *.jpg *.jpeg *.bmp *.webp);;All files (*.*)",
        "patch_filter": "Skin patches (*.json);;All files (*.*)",
        "startup_error_title": "Startup error",
        "startup_error_message": "Could not update Windows startup setting.\n\n{error}",
        "choose_programs_title": "Choose programs or shortcuts",
        "program_filter": "Programs and shortcuts (*.exe *.lnk *.bat *.cmd *.url *.ps1 *.msi);;All files (*.*)",
        "steam_import_title": "Steam import",
        "steam_none_message": "No installed Steam games were found.\n\nIf Steam is installed in a custom location, start Steam once and try again.",
        "steam_all_existing_message": "Found {count} Steam game(s), but all are already in the launcher.",
        "steam_added_message": "Added {count} Steam game(s).",
        "steam_icons_updated_message": "Updated icons for {count} existing Steam game(s).",
        "steam_added_icons_updated_message": "Added {added} Steam game(s) and updated icons for {updated} existing game(s).",
        "steam_import_busy_message": "Steam library scan is already running.",
        "steam_import_error_message": "Could not import Steam games.\n\n{error}",
        "yes": "Yes",
        "no": "No",
        "no_or_unknown": "No or unknown",
        "not_found_value": "Not found",
        "steam_no_user": "No remembered Steam user was found.",
        "steam_auto_login": "Auto-login remembered: {value}",
        "steam_login_status_title": "Steam login status",
        "steam_login_status_message": (
            "Local Steam status check\n\n"
            "Steam installed: {installed}\n"
            "Steam running: {running}\n"
            "Likely login available: {likely_login}\n"
            "Recent remembered user: {user_line}\n\n"
            "Steam locations:\n{roots}\n\n"
            "Note: this does not read passwords and cannot fully verify Steam's online session. "
            "If Steam is logged out, launching a Steam game should show Steam's own login window."
        ),
        "missing_save_message": "Name and path are required.",
        "not_found_title": "Not found",
        "not_found_message": "Path was not found:\n\n{path}",
        "steam_login_required_title": "Steam login required",
        "steam_login_required_message": (
            "Please log in to your Steam account.\n\n"
            "The local status check could not confirm Steam login or auto-login information. "
            "Press OK to continue launching Steam."
        ),
        "launch_error_title": "Launch error",
        "launch_error_message": "Could not launch this item.\n\n{error}",
        "terminate_title": "Close program",
        "terminate_message": "Send a normal close request to '{name}' ({count} matching process(es))?",
        "terminate_not_supported": "This item cannot be closed safely because its process could not be identified.",
        "terminate_error_title": "Close error",
        "terminate_error_message": "Could not send a normal close request.\n\n{error}",
        "force_terminate_title": "Force stop program",
        "force_terminate_message": (
            "Force-stop '{name}' ({count} matching process(es))?\n\n"
            "Unsaved data may be lost. Only the verified matching processes will be stopped."
        ),
        "force_terminate_error_message": "Could not force-stop the verified process(es).\n\n{error}",
        "running_badge_hint": "Running ({count} matching process(es))",
        "remove_title": "Remove",
        "remove_message": "Remove '{name}' from the launcher?",
        "remove_favorite_disabled": "Favorite items are protected. Unfavorite this item before removing it.",
        "status_remove_favorite_locked": "Favorite item is protected: {name}",
        "choose_file_title": "Choose a file",
        "choose_shortcut_title": "Choose a shortcut",
        "shortcut_filter": "Windows shortcuts (*.lnk);;All files (*.*)",
        "choose_working_folder_title": "Choose working folder",
        "choose_icon_title": "Choose icon source",
        "icon_filter": "Icon sources (*.ico *.exe *.dll *.lnk);;All files (*.*)",
        "toggle_favorite": "Toggle favorite",
        "favorite_badge_hint": "Click the star badge area to toggle favorite.",
        "open_location": "Open location",
        "load_error_title": "Load error",
        "load_error_message": "Could not read app list.\n\n{error}",
        "save_error_title": "Save error",
        "save_error_message": "Could not save app list.\n\n{error}",
        "skin_save_error_message": "Could not save skin settings.\n\n{error}",
        "schema_blocked_title": "Newer app list format",
        "schema_blocked_message": (
            "This app list uses data format v{version}. This build supports v{supported}. "
            "Update PC Cafe Launcher before editing this app list."
        ),
        "schema_save_blocked_title": "Save blocked",
        "schema_save_blocked_message": (
            "Saving is disabled because the app list uses data format v{version}. "
            "This build supports v{supported}. Update PC Cafe Launcher before editing this app list."
        ),
        "status_open_location_error": "Could not open location: {error}",
    },
    "ko": {
        "search": "검색",
        "search_placeholder": "이름, 경로, 카테고리 검색",
        "edit": "편집",
        "skin": "스킨",
        "close": "닫기",
        "close_options_title": "닫기 옵션",
        "close_options_message": "프로그램을 종료하시겠습니까?",
        "close_minimize": "프로그램 최소화",
        "close_exit": "종료",
        "tray_restore": "런처 열기",
        "tray_exit": "종료",
        "tray_tooltip": "PC Cafe Launcher가 백그라운드에서 실행 중입니다.",
        "duplicate_instance_title": "이미 실행 중",
        "duplicate_instance_message": "이미 런처를 실행중입니다.",
        "mode_easy": "쉬움",
        "mode_advanced": "고급",
        "icon_only_mode": "아이콘 전용 모드",
        "icon_only_exit": "일반 화면으로",
        "icon_only_restore_tooltip": "일반 런처 화면으로 돌아갑니다.",
        "hide_details": "고급",
        "show_details": "쉬움",
        "add_program": "프로그램 또는 바로가기 추가",
        "add_uri": "URI 추가",
        "import_steam": "설치된 Steam 게임 가져오기",
        "steam_status": "Steam 로그인 상태 확인",
        "remove_selected": "선택 항목 제거",
        "startup": "Windows 시작 시 자동 실행",
        "language": "언어",
        "selected_item": "선택 항목",
        "name": "이름",
        "target_path": "실행 파일 경로 또는 링크",
        "shortcut_path": "바로가기 경로 (.lnk)",
        "arguments": "실행 인자",
        "working_folder": "작업 폴더",
        "icon_source": "아이콘 소스",
        "category": "카테고리",
        "favorite": "즐겨찾기",
        "allow_multiple_instances": "중복 실행 허용",
        "allow_multiple_instances_hint": "이미 실행 중이어도 실행 동작을 계속 사용할 수 있게 합니다.",
        "save": "저장",
        "run": "실행",
        "terminate": "종료",
        "force_terminate": "강제 종료",
        "terminating": "종료 중…",
        "launch_checking": "실행 확인 중…",
        "remove": "제거",
        "location": "위치 열기",
        "hint": "아이콘을 더블 클릭하거나 선택 항목의 현재 동작 버튼을 사용합니다.",
        "icon_size_decrease": "아이콘 축소",
        "icon_size_increase": "아이콘 확대",
        "icon_size_decrease_short": "아이콘 축소",
        "icon_size_increase_short": "아이콘 확대",
        "filter_all": "전체",
        "filter_favorites": "즐겨찾기",
        "status_ready": "준비됨",
        "status_display_prefix": "상태: {message}",
        "status_title_search": "검색",
        "status_title_category": "카테고리",
        "status_title_selected": "선택",
        "status_title_icon_size": "아이콘",
        "status_value_none": "없음",
        "status_value_selected_none": "선택 없음",
        "status_icon_current": "{size}px",
        "status_icon_min": "{size}px 최소",
        "status_icon_max": "{size}px 최대",
        "status_skin_saved": "스킨 저장됨",
        "status_detail_panel_hidden": "쉬움 모드",
        "status_detail_panel_shown": "고급 모드",
        "status_icon_only_on": "아이콘 전용 모드입니다. 바로가기 실행만 가능합니다.",
        "status_icon_only_off": "일반 런처 화면으로 돌아왔습니다.",
        "status_startup": "Windows 자동 실행 {state}",
        "state_enabled": "켜짐",
        "state_disabled": "꺼짐",
        "status_showing": "{shown} / {total} 표시 중",
        "status_selected": "선택됨: {name}",
        "status_added_count": "{count}개 항목 추가됨",
        "status_added": "추가됨: {name}",
        "status_imported": "Steam 게임 {count}개 가져옴",
        "status_steam_import_scanning": "Steam 라이브러리를 확인하는 중...",
        "steam_import_loading": "Steam 라이브러리 불러오는 중",
        "status_saved": "저장됨: {name}",
        "status_favorite_added": "즐겨찾기에 추가됨: {name}",
        "status_favorite_removed": "즐겨찾기에서 해제됨: {name}",
        "status_launched": "실행됨: {name}",
        "status_running": "실행 중: {name} (프로세스 {count}개)",
        "status_launch_blocked": "{name}은(는) 이미 실행 중입니다. 중복 실행이 차단되어 있습니다.",
        "status_launch_checking": "{name}의 실행 여부를 안전하게 확인하는 중입니다...",
        "status_launch_check_failed": "{name}의 실행 여부를 안전하게 확인하지 못했습니다.",
        "status_terminating": "종료 신호 전송됨: {name}",
        "status_terminated": "종료됨: {name}",
        "status_terminate_pending": "{name}이(가) 아직 종료되지 않았습니다. 필요하면 우클릭 메뉴의 강제 종료를 사용하세요.",
        "status_force_terminated": "강제 종료됨: {name}",
        "status_language": "언어 변경됨: {language_name}",
        "status_icon_size": "아이콘 크기: {size}px",
        "add_uri_title": "URI 추가",
        "uri_placeholder": "steam://rungameid/000000 또는 다른 URI",
        "missing_value_title": "값이 부족합니다",
        "missing_uri_message": "이름과 URI를 입력해야 합니다.",
        "invalid_uri_title": "올바르지 않은 URI",
        "invalid_uri_message": "steam://rungameid/000000 같은 URI를 입력하세요.",
        "skin_title": "스킨",
        "fixed_skin_warning_title": "창 크기 고정 안내",
        "fixed_skin_warning_message": (
            "이미지 또는 패치 기반 스킨은 화면 구성이 어긋나지 않도록 창 크기가 고정됩니다.\n\n"
            "고급 모드: {advanced_width} x {height}\n"
            "쉬움 모드: {easy_width} x {height}\n\n"
            "이 스킨을 적용할까요?"
        ),
        "choose": "선택",
        "browse": "찾아보기",
        "clear": "지우기",
        "preset": "프리셋",
        "accent": "강조 색상",
        "font_color": "폰트 컬러",
        "background_image": "배경 이미지",
        "skin_basic_section": "기본 스킨",
        "skin_background_section": "배경 이미지",
        "skin_profile_section": "스킨 프로필",
        "skin_profile": "프로필",
        "skin_profile_none": "없음 / 직접 설정",
        "skin_profile_description_empty": "설치된 스킨 프로필을 선택하거나 색상/배경 이미지를 직접 설정합니다.",
        "skin_preview_section": "미리보기",
        "skin_preview_list": "아이콘 목록",
        "skin_preview_detail": "선택 항목",
        "skin_preview_button": "실행",
        "skin_background_notice": "이미지 배경을 사용하면 UI 정렬을 위해 창 크기가 고정될 수 있습니다.",
        "patch_file": "패치 파일",
        "image_overlay": "이미지 어둡게",
        "panel_opacity": "패널 불투명도",
        "border_opacity": "테두리 불투명도",
        "ok": "확인",
        "cancel": "취소",
        "choose_accent_title": "강조 색상 선택",
        "choose_font_color_title": "폰트 컬러 선택",
        "choose_background_title": "배경 이미지 선택",
        "choose_patch_title": "스킨 패치 선택",
        "image_filter": "이미지 (*.png *.jpg *.jpeg *.bmp *.webp);;모든 파일 (*.*)",
        "patch_filter": "스킨 패치 (*.json);;모든 파일 (*.*)",
        "startup_error_title": "자동 실행 오류",
        "startup_error_message": "Windows 자동 실행 설정을 변경하지 못했습니다.\n\n{error}",
        "choose_programs_title": "프로그램 또는 바로가기 선택",
        "program_filter": "프로그램 및 바로가기 (*.exe *.lnk *.bat *.cmd *.url *.ps1 *.msi);;모든 파일 (*.*)",
        "steam_import_title": "Steam 가져오기",
        "steam_none_message": "설치된 Steam 게임을 찾지 못했습니다.\n\nSteam을 사용자 지정 위치에 설치했다면 Steam을 한 번 실행한 뒤 다시 시도하세요.",
        "steam_all_existing_message": "Steam 게임 {count}개를 찾았지만 모두 이미 런처에 등록되어 있습니다.",
        "steam_added_message": "Steam 게임 {count}개를 추가했습니다.",
        "steam_icons_updated_message": "기존 Steam 게임 {count}개의 아이콘을 업데이트했습니다.",
        "steam_added_icons_updated_message": "Steam 게임 {added}개를 추가하고 기존 게임 {updated}개의 아이콘을 업데이트했습니다.",
        "steam_import_busy_message": "이미 Steam 라이브러리를 확인하는 중입니다.",
        "steam_import_error_message": "Steam 게임을 가져오지 못했습니다.\n\n{error}",
        "yes": "예",
        "no": "아니요",
        "no_or_unknown": "아니요 또는 알 수 없음",
        "not_found_value": "찾을 수 없음",
        "steam_no_user": "기억된 Steam 사용자를 찾지 못했습니다.",
        "steam_auto_login": "자동 로그인 기억됨: {value}",
        "steam_login_status_title": "Steam 로그인 상태",
        "steam_login_status_message": (
            "로컬 Steam 상태 확인\n\n"
            "Steam 설치됨: {installed}\n"
            "Steam 실행 중: {running}\n"
            "로그인 가능성 확인: {likely_login}\n"
            "최근 기억된 사용자: {user_line}\n\n"
            "Steam 위치:\n{roots}\n\n"
            "참고: 이 기능은 비밀번호를 읽지 않으며 온라인 세션을 완전히 검증하지 않습니다. "
            "Steam에서 로그아웃된 상태라면 Steam 게임 실행 시 Steam 자체 로그인 창이 표시될 수 있습니다."
        ),
        "missing_save_message": "이름과 경로를 입력해야 합니다.",
        "not_found_title": "찾을 수 없음",
        "not_found_message": "경로를 찾을 수 없습니다:\n\n{path}",
        "steam_login_required_title": "Steam 로그인 필요",
        "steam_login_required_message": (
            "Steam 계정을 로그인 해주십시오.\n\n"
            "로컬 상태 확인상 Steam 로그인 또는 자동 로그인 정보가 확인되지 않았습니다. "
            "확인을 누르면 Steam 실행을 계속합니다."
        ),
        "launch_error_title": "실행 오류",
        "launch_error_message": "이 항목을 실행하지 못했습니다.\n\n{error}",
        "terminate_title": "프로그램 종료",
        "terminate_message": "'{name}'과(와) 일치하는 프로세스 {count}개에 정상 종료 신호를 보낼까요?",
        "terminate_not_supported": "프로세스를 안전하게 식별할 수 없어 이 항목을 종료할 수 없습니다.",
        "terminate_error_title": "종료 오류",
        "terminate_error_message": "정상 종료 신호를 보내지 못했습니다.\n\n{error}",
        "force_terminate_title": "프로그램 강제 종료",
        "force_terminate_message": (
            "'{name}'과(와) 일치하는 프로세스 {count}개를 강제로 종료할까요?\n\n"
            "저장하지 않은 데이터가 손실될 수 있습니다. 다시 검증된 일치 프로세스만 종료합니다."
        ),
        "force_terminate_error_message": "검증된 프로세스를 강제로 종료하지 못했습니다.\n\n{error}",
        "running_badge_hint": "실행 중 (일치 프로세스 {count}개)",
        "remove_title": "제거",
        "remove_message": "'{name}' 항목을 런처에서 제거할까요?",
        "remove_favorite_disabled": "즐겨찾기 항목은 보호됩니다. 즐겨찾기를 해제한 뒤 제거하세요.",
        "status_remove_favorite_locked": "즐겨찾기 항목은 보호됨: {name}",
        "choose_file_title": "파일 선택",
        "choose_shortcut_title": "바로가기 선택",
        "shortcut_filter": "Windows 바로가기 (*.lnk);;모든 파일 (*.*)",
        "choose_working_folder_title": "작업 폴더 선택",
        "choose_icon_title": "아이콘 소스 선택",
        "icon_filter": "아이콘 소스 (*.ico *.exe *.dll *.lnk);;모든 파일 (*.*)",
        "toggle_favorite": "즐겨찾기 전환",
        "favorite_badge_hint": "별 배지 영역을 클릭해 즐겨찾기를 전환합니다.",
        "open_location": "위치 열기",
        "load_error_title": "불러오기 오류",
        "load_error_message": "앱 목록을 읽지 못했습니다.\n\n{error}",
        "save_error_title": "저장 오류",
        "save_error_message": "앱 목록을 저장하지 못했습니다.\n\n{error}",
        "skin_save_error_message": "스킨 설정을 저장하지 못했습니다.\n\n{error}",
        "schema_blocked_title": "새 앱 목록 형식",
        "schema_blocked_message": (
            "이 앱 목록은 데이터 형식 v{version}을 사용합니다. 현재 빌드는 v{supported}까지 지원합니다. "
            "앱 목록을 편집하기 전에 PC Cafe Launcher를 업데이트해 주세요."
        ),
        "schema_save_blocked_title": "저장 차단됨",
        "schema_save_blocked_message": (
            "앱 목록이 데이터 형식 v{version}을 사용하기 때문에 저장을 차단했습니다. "
            "현재 빌드는 v{supported}까지 지원합니다. 앱 목록을 편집하기 전에 PC Cafe Launcher를 업데이트해 주세요."
        ),
        "status_open_location_error": "위치를 열지 못했습니다: {error}",
    },
}


def tr_text(key: str, language: str = DEFAULT_LANGUAGE, **values: Any) -> str:
    language = language if language in TRANSLATIONS else DEFAULT_LANGUAGE
    template = TRANSLATIONS.get(language, {}).get(key, TRANSLATIONS["en"].get(key, key))
    return template.format(**values) if values else template


def set_dialog_button_texts(buttons: QDialogButtonBox, language: str) -> None:
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
    if ok_button is not None:
        ok_button.setText(tr_text("ok", language))
    if cancel_button is not None:
        cancel_button.setText(tr_text("cancel", language))


SKIN_PRESETS: dict[str, dict[str, str]] = {
    "Arcade Dark": {
        "base": "#0f1217",
        "panel": "#1b2029",
        "panel_alt": "#0a0c11",
        "border": "#2d3641",
        "text": "#f3f6fb",
        "muted": "#93a2b3",
        "button": "#242b34",
        "button_hover": "#323c48",
        "selection": "#1f6857",
        "accent": "#4dd39d",
    },
    "Midnight Blue": {
        "base": "#111923",
        "panel": "#1d2936",
        "panel_alt": "#0d141d",
        "border": "#334456",
        "text": "#f1f6fb",
        "muted": "#9dafbf",
        "button": "#263747",
        "button_hover": "#31485c",
        "selection": "#244d72",
        "accent": "#58a6ff",
    },
    "Mecha Lobby Blue": {
        "base": "#031246",
        "panel": "#081b59",
        "panel_alt": "#020a2b",
        "border": "#5ebaff",
        "text": "#f6fbff",
        "muted": "#b8d8ff",
        "button": "#102d78",
        "button_hover": "#1855b8",
        "selection": "#0a7bd8",
        "accent": "#23c7ff",
    },
    "Rift Gold": {
        "base": "#07111f",
        "panel": "#111b2b",
        "panel_alt": "#06101d",
        "border": "#34506c",
        "text": "#f5e7c8",
        "muted": "#9fb2c8",
        "button": "#162338",
        "button_hover": "#213653",
        "selection": "#24515c",
        "accent": "#c9a557",
    },
    "Studio Light": {
        "base": "#eef1f5",
        "panel": "#ffffff",
        "panel_alt": "#f8fafc",
        "border": "#c8d0da",
        "text": "#17202a",
        "muted": "#657386",
        "button": "#e4e9f0",
        "button_hover": "#d8e0ea",
        "selection": "#cde8dc",
        "accent": "#1b8a63",
    },
    "Warm Graphite": {
        "base": "#181615",
        "panel": "#252220",
        "panel_alt": "#12100f",
        "border": "#453d38",
        "text": "#f7f1ec",
        "muted": "#b0a39a",
        "button": "#342f2b",
        "button_hover": "#423b36",
        "selection": "#604331",
        "accent": "#e39b5c",
    },
}


DEFAULT_SKIN_PATCH: dict[str, Any] = {
    "palette": {},
    "assets": {
        "main_frame": "",
        "detail_frame": "",
        "button": "",
        "button_hover": "",
        "button_pressed": "",
        "input": "",
        "input_focus": "",
        "list_selection": "",
        "button_label_save_ko": "",
        "button_label_run_ko": "",
        "button_label_remove_ko": "",
        "button_label_location_ko": "",
        "button_label_skin_ko": "",
        "button_label_edit_ko": "",
        "button_label_mode_easy_ko": "",
        "button_label_mode_advanced_ko": "",
        "button_label_save_en": "",
        "button_label_run_en": "",
        "button_label_remove_en": "",
        "button_label_location_en": "",
        "button_label_skin_en": "",
        "button_label_edit_en": "",
        "button_label_mode_easy_en": "",
        "button_label_mode_advanced_en": "",
        "button_icon_save": "",
        "button_icon_run": "",
        "button_icon_remove": "",
        "button_icon_location": "",
        "button_icon_skin": "",
        "button_icon_edit": "",
        "button_icon_mode_easy": "",
        "button_icon_mode_advanced": "",
    },
    "ui": {
        "detail_panel_width": 370,
        "root_margin": 16,
        "panel_spacing": 14,
        "main_panel_spacing": 12,
        "panel_radius": 8,
        "control_radius": 6,
        "button_radius": 6,
        "button_min_height": 40,
        "toolbar_button_min_height": 42,
        "detail_field_min_height": 42,
        "base_font_size": 13,
        "detail_title_font_size": 20,
        "label_font_size": 13,
        "control_font_size": 13,
        "button_font_size": 13,
        "hint_font_size": 13,
        "list_radius": 8,
        "list_item_radius": 8,
        "icon_grid_width": 88,
        "icon_grid_height": 78,
        "advanced_window_width": DEFAULT_ADVANCED_WINDOW_WIDTH,
        "easy_window_width": DEFAULT_EASY_WINDOW_WIDTH,
        "window_height": DEFAULT_WINDOW_HEIGHT,
        "window_corner_radius": DEFAULT_WINDOW_CORNER_RADIUS,
        "background_anchor": "center",
        "background_vertical_anchor": "center",
        "frame_slice": 28,
        "detail_frame_slice": 28,
        "button_image_slice": 12,
        "input_image_slice": 10,
        "selection_image_slice": 10,
        "background_crop_mode": "advanced",
        "fallback_icon_style": "classic",
        "fallback_icon_bg": "",
        "fallback_icon_border": "",
        "fallback_icon_text": "",
        "detail_panel_alpha": -1,
        "list_panel_alpha": -1,
        "input_alpha": -1,
        "button_alpha": -1,
        "button_hover_alpha": -1,
        "disabled_alpha": -1,
        "status_alpha": -1,
        "selection_alpha": -1,
        "border_alpha": -1,
        "panel_border_width": 1,
        "control_border_width": 1,
        "button_border_width": 1,
        "selection_border_width": 1,
    },
}


def deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def schema_version_value(data: dict[str, Any], default: int = 0) -> int:
    value = data.get(SCHEMA_VERSION_KEY, default)
    if isinstance(value, bool):
        return default
    try:
        version = int(value)
    except (TypeError, ValueError):
        return default
    return max(0, version)


def semantic_version(value: Any) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(value or "").strip())
    if match is None:
        return None
    return tuple(int(part) for part in match.groups())


class UnsupportedAppListSchemaError(ValueError):
    def __init__(self, version: int) -> None:
        self.version = version
        super().__init__(
            f"Unsupported app list schema version: {version} "
            f"(supported: {APP_LIST_SCHEMA_VERSION})"
        )


def store_capped_cache(cache: dict[Any, Any], key: Any, value: Any, limit: int) -> None:
    cache[key] = value
    while len(cache) > limit:
        cache.pop(next(iter(cache)), None)


@dataclass
class SkinSettings:
    preset: str = "Arcade Dark"
    accent: str = "#4dd39d"
    font_color: str = ""
    background_image: str = ""
    patch_file: str = ""
    overlay: int = 72
    panel_opacity: int = 82
    border_opacity: int = 100
    language: str = DEFAULT_LANGUAGE
    detail_panel_visible: bool = True
    icon_only: bool = False
    icon_size: int = DEFAULT_ICON_SIZE

    @classmethod
    def load(cls, path: Path) -> "SkinSettings":
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return cls()
        if not isinstance(data, dict):
            return cls()

        defaults = cls()
        settings = cls()

        def text_value(key: str, default: str) -> str:
            value = data.get(key, default)
            return value if isinstance(value, str) else default

        def int_value(key: str, default: int, low: int, high: int) -> int:
            try:
                value = int(data.get(key, default))
            except (TypeError, ValueError):
                value = default
            return max(low, min(high, value))

        def bool_value(key: str, default: bool) -> bool:
            value = data.get(key, default)
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                normalized = value.strip().lower()
                if normalized in {"1", "true", "yes", "on"}:
                    return True
                if normalized in {"0", "false", "no", "off"}:
                    return False
            return default

        settings.preset = text_value("preset", defaults.preset)
        if settings.preset not in SKIN_PRESETS:
            settings.preset = defaults.preset
        settings.accent = text_value("accent", defaults.accent)
        if not is_hex_color(settings.accent):
            settings.accent = SKIN_PRESETS[settings.preset]["accent"]
        settings.font_color = text_value("font_color", defaults.font_color)
        if settings.font_color and not is_hex_color(settings.font_color):
            settings.font_color = defaults.font_color
        settings.background_image = text_value("background_image", defaults.background_image)
        settings.patch_file = text_value("patch_file", defaults.patch_file)
        settings.overlay = int_value("overlay", defaults.overlay, 0, 95)
        settings.panel_opacity = int_value("panel_opacity", defaults.panel_opacity, 0, 100)
        settings.border_opacity = int_value("border_opacity", defaults.border_opacity, 0, 100)
        settings.language = text_value("language", defaults.language)
        if settings.language not in SUPPORTED_LANGUAGES:
            settings.language = defaults.language
        settings.detail_panel_visible = bool_value("detail_panel_visible", defaults.detail_panel_visible)
        settings.icon_only = bool_value("icon_only", defaults.icon_only)
        settings.icon_size = nearest_icon_size(data.get("icon_size", defaults.icon_size))
        return settings

    def save(self, path: Path) -> None:
        data = {SCHEMA_VERSION_KEY: SKIN_SETTINGS_SCHEMA_VERSION, **asdict(self)}
        lock_path = acquire_skin_operation_lock(path.parent, "settings-save")
        try:
            atomic_write_json(path, data, uuid.uuid4().hex)
        finally:
            release_skin_operation_lock(lock_path)

    def palette(self) -> dict[str, str]:
        values = dict(SKIN_PRESETS.get(self.preset, SKIN_PRESETS["Arcade Dark"]))
        patch = load_skin_patch(self.patch_file)
        patch_palette = patch.get("palette", {})
        if isinstance(patch_palette, dict):
            for key, value in patch_palette.items():
                if isinstance(value, str) and key in values:
                    values[key] = value
        font_colors = patch.get("font_colors", {})
        if isinstance(font_colors, dict):
            aliases = {
                "text": "text",
                "primary": "text",
                "foreground": "text",
                "muted": "muted",
                "secondary": "muted",
                "label": "muted",
            }
            for source, target in aliases.items():
                value = font_colors.get(source)
                if isinstance(value, str) and is_hex_color(value):
                    values[target] = value
        if is_hex_color(self.font_color):
            values["text"] = self.font_color
            values["muted"] = self.font_color
        values["accent"] = self.accent
        values["selection_border"] = self.accent
        values["focus"] = self.accent
        return values


def is_hex_color(value: str) -> bool:
    return bool(re.match(r"^#[0-9a-fA-F]{6}$", str(value).strip()))


def qcolor(value: str) -> QColor:
    color = QColor(value)
    if not color.isValid():
        return QColor("#15171b")
    return color


def nearest_icon_size(value: Any) -> int:
    try:
        size = int(value)
    except (TypeError, ValueError):
        return DEFAULT_ICON_SIZE
    size = max(ICON_SIZE_STEPS[0], min(ICON_SIZE_STEPS[-1], size))
    return min(ICON_SIZE_STEPS, key=lambda step: abs(step - size))


def is_app_relative_path(path: Path, root: Path | None = None) -> bool:
    root = root or APP_DIR.resolve()
    try:
        path.resolve().relative_to(root)
        return True
    except (OSError, ValueError):
        return False


def existing_path(value: str, *, allow_external_absolute: bool = False) -> Path | None:
    raw_path = value.strip()
    if not raw_path:
        return None
    path = Path(raw_path)
    if not path.is_absolute():
        path = APP_DIR / path
        if not is_app_relative_path(path):
            return None
    elif not allow_external_absolute and not is_app_relative_path(path):
        return None
    try:
        resolved = path.resolve()
    except OSError:
        return None
    return resolved if resolved.exists() else None


def background_image_path(value: str) -> Path | None:
    return existing_path(value, allow_external_absolute=True)


def app_relative_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(APP_DIR.resolve()).as_posix()
    except ValueError:
        return str(path)


def skin_patch_path(value: str) -> Path | None:
    patch_path = value.strip()
    if not patch_path:
        return None
    path = Path(patch_path)
    if not path.is_absolute():
        path = APP_DIR / path
    return path if path.exists() else None


_SKIN_PATCH_CACHE: dict[tuple[str, int, int], dict[str, Any]] = {}
_SKIN_PATCH_CACHE_KEYS: dict[str, tuple[str, int, int]] = {}


def clear_skin_patch_cache() -> None:
    _SKIN_PATCH_CACHE.clear()
    _SKIN_PATCH_CACHE_KEYS.clear()


def load_skin_patch(value: str) -> dict[str, Any]:
    path = skin_patch_path(value)
    if path is None:
        return {}
    try:
        resolved = path.resolve()
        stat = resolved.stat()
    except OSError:
        return {}
    path_key = str(resolved).casefold()
    cache_key = (path_key, stat.st_mtime_ns, stat.st_size)
    cached = _SKIN_PATCH_CACHE.get(cache_key)
    if cached is not None:
        return cached
    try:
        data = json.loads(resolved.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    elif (schema := data.get("schema")) is not None and schema != SKIN_PATCH_SCHEMA:
        data = {}

    previous_key = _SKIN_PATCH_CACHE_KEYS.get(path_key)
    if previous_key is not None and previous_key != cache_key:
        _SKIN_PATCH_CACHE.pop(previous_key, None)
    _SKIN_PATCH_CACHE_KEYS[path_key] = cache_key
    _SKIN_PATCH_CACHE[cache_key] = data
    while len(_SKIN_PATCH_CACHE) > 32:
        evicted_key = next(iter(_SKIN_PATCH_CACHE))
        _SKIN_PATCH_CACHE.pop(evicted_key, None)
        if _SKIN_PATCH_CACHE_KEYS.get(evicted_key[0]) == evicted_key:
            _SKIN_PATCH_CACHE_KEYS.pop(evicted_key[0], None)
    return data


def skin_patch_requires_fixed_window(value: str) -> bool:
    patch = load_skin_patch(value)
    if not patch:
        return False

    settings = patch.get("settings", {})
    if isinstance(settings, dict) and str(settings.get("background_image", "")).strip():
        return True

    assets = patch.get("assets", {})
    if isinstance(assets, dict) and any(str(asset).strip() for asset in assets.values()):
        return True

    ui = patch.get("ui", {})
    return isinstance(ui, dict) and bool(ui)


def skin_profile_name_from_path(path: Path) -> str:
    name = path.stem
    for suffix in ("_patch", "-patch"):
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name.replace("_", " ").replace("-", " ").title()


def discover_skin_profiles(current_patch_file: str = "") -> list[dict[str, str]]:
    candidate_paths: list[Path] = []
    patches_dir = APP_DIR / "skins" / "patches"
    if patches_dir.exists():
        candidate_paths.extend(sorted(patches_dir.glob("*.json")))
    current_path = skin_patch_path(current_patch_file)
    if current_path is not None and current_path not in candidate_paths:
        candidate_paths.append(current_path)

    profiles: list[dict[str, str]] = []
    seen: set[str] = set()
    for path in candidate_paths:
        resolved = str(path.resolve()).lower()
        if resolved in seen:
            continue
        seen.add(resolved)
        patch_file = app_relative_path(path)
        patch = load_skin_patch(patch_file)
        name = str(patch.get("name") or "").strip() if isinstance(patch, dict) else ""
        concept = str(patch.get("concept") or "").strip() if isinstance(patch, dict) else ""
        profiles.append(
            {
                "name": name or skin_profile_name_from_path(path),
                "patch_file": patch_file,
                "concept": concept,
            }
        )
    profiles.sort(key=lambda profile: profile["name"].lower())
    return profiles


def skin_ui_patch(skin: SkinSettings) -> dict[str, Any]:
    patch = load_skin_patch(skin.patch_file)
    ui_patch = patch.get("ui", {}) if isinstance(patch, dict) else {}
    if not isinstance(ui_patch, dict):
        ui_patch = {}
    return deep_merge(DEFAULT_SKIN_PATCH["ui"], ui_patch)


def skin_asset_patch(skin: SkinSettings) -> dict[str, str]:
    patch = load_skin_patch(skin.patch_file)
    asset_patch = patch.get("assets", {}) if isinstance(patch, dict) else {}
    if not isinstance(asset_patch, dict):
        asset_patch = {}
    merged = deep_merge(DEFAULT_SKIN_PATCH["assets"], asset_patch)
    return {key: str(value) for key, value in merged.items()}


def int_patch_value(values: dict[str, Any], key: str, default: int, low: int, high: int) -> int:
    try:
        value = int(values.get(key, default))
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


def alpha_patch_value(values: dict[str, Any], key: str, default: int) -> int:
    try:
        value = int(values.get(key, -1))
    except (TypeError, ValueError):
        value = -1
    if value < 0:
        value = default
    return max(0, min(255, value))


def skin_asset_path(value: str) -> Path | None:
    return existing_path(value, allow_external_absolute=False)


def direct_apply_issue(label: str, message: str, field: str = "") -> dict[str, str]:
    return {"label": label, "message": message, "field": field}


def direct_apply_status_label(status: str) -> str:
    return {
        "ready": "적용 가능",
        "warning": "주의 필요",
        "blocked": "차단됨",
        "launcher_missing": "런처 없음",
        "adapter_stub": "스텁 검토",
        "error": "오류",
    }.get(status, "확인 필요")


def direct_apply_json_response(payload: dict[str, Any]) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def strict_json_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Duplicate JSON key: {key}")
        data[key] = value
    return data


def safe_zip_member_name(value: str, *, field: str, errors: list[dict[str, str]]) -> str:
    raw = str(value or "").replace("\\", "/")
    if not raw:
        errors.append(direct_apply_issue("안전하지 않은 경로", "ZIP 내부 경로가 비어 있음", field))
        return ""
    if raw != raw.strip() or any(ord(character) < 32 for character in raw):
        errors.append(direct_apply_issue("안전하지 않은 경로", f"공백 또는 제어 문자가 포함된 경로는 허용되지 않음: {raw!r}", field))
        return ""
    if raw.startswith("/") or re.match(r"^[a-zA-Z]:", raw):
        errors.append(direct_apply_issue("안전하지 않은 경로", f"절대 경로는 허용되지 않음: {raw}", field))
        return ""
    if ":" in raw:
        errors.append(direct_apply_issue("안전하지 않은 경로", f"대체 데이터 스트림 경로는 허용되지 않음: {raw}", field))
        return ""
    if re.search(r'[<>"|?*]', raw):
        errors.append(direct_apply_issue("안전하지 않은 경로", f"Windows에서 사용할 수 없는 문자가 포함됨: {raw}", field))
        return ""

    path = PurePosixPath(raw)
    if any(part in {"", ".", ".."} for part in path.parts):
        errors.append(direct_apply_issue("안전하지 않은 경로", f"상위 경로 이동은 허용되지 않음: {raw}", field))
        return ""
    for part in path.parts:
        if part.endswith((" ", ".")):
            errors.append(direct_apply_issue("안전하지 않은 경로", f"공백 또는 마침표로 끝나는 경로는 허용되지 않음: {raw}", field))
            return ""
        device_name = part.split(".", 1)[0].upper()
        if device_name in WINDOWS_RESERVED_FILE_NAMES:
            errors.append(direct_apply_issue("안전하지 않은 경로", f"Windows 예약 파일 이름은 허용되지 않음: {raw}", field))
            return ""
    if len(path.as_posix()) > SKIN_BUNDLE_MAX_MEMBER_NAME_LENGTH:
        errors.append(
            direct_apply_issue(
                "ZIP 경로 한도 초과",
                f"ZIP 내부 경로가 {SKIN_BUNDLE_MAX_MEMBER_NAME_LENGTH}자를 초과함: {raw}",
                field,
            )
        )
        return ""
    if len(path.parts) > SKIN_BUNDLE_MAX_MEMBER_DEPTH:
        errors.append(
            direct_apply_issue(
                "ZIP 경로 한도 초과",
                f"ZIP 내부 경로 깊이가 {SKIN_BUNDLE_MAX_MEMBER_DEPTH}단계를 초과함: {raw}",
                field,
            )
        )
        return ""
    return path.as_posix()


def validate_zip_limits(zf: zipfile.ZipFile, errors: list[dict[str, str]]) -> dict[str, str]:
    infos = zf.infolist()
    if len(infos) > SKIN_BUNDLE_MAX_MEMBERS:
        errors.append(
            direct_apply_issue(
                "ZIP 한도 초과",
                f"ZIP 항목 수가 {SKIN_BUNDLE_MAX_MEMBERS}개를 초과함",
                "zip.members",
            )
        )

    total_size = 0
    member_map: dict[str, str] = {}
    casefold_member_map: dict[str, str] = {}
    for info in infos:
        safe_name = safe_zip_member_name(info.filename, field="zip.members", errors=errors)
        if safe_name and not info.is_dir():
            if safe_name in member_map:
                errors.append(direct_apply_issue("ZIP 경로 중복", f"중복된 ZIP 내부 경로: {safe_name}", info.filename))
            elif safe_name.casefold() in casefold_member_map:
                errors.append(
                    direct_apply_issue(
                        "ZIP 경로 대소문자 충돌",
                        f"Windows에서 같은 파일로 해석될 수 있는 ZIP 경로: {casefold_member_map[safe_name.casefold()]} / {safe_name}",
                        info.filename,
                    )
                )
            else:
                member_map[safe_name] = info.filename
                casefold_member_map[safe_name.casefold()] = safe_name
        file_type = (info.external_attr >> 16) & 0o170000
        if file_type == 0o120000:
            errors.append(direct_apply_issue("지원하지 않는 ZIP 항목", f"심볼릭 링크 항목은 허용되지 않음: {info.filename}", info.filename))
        if info.file_size > SKIN_BUNDLE_MAX_MEMBER_BYTES:
            errors.append(
                direct_apply_issue(
                    "ZIP 한도 초과",
                    f"{info.filename} 파일이 {SKIN_BUNDLE_MAX_MEMBER_BYTES // (1024 * 1024)}MB를 초과함",
                    info.filename,
                )
            )
        if info.file_size > 0:
            if info.compress_size <= 0:
                errors.append(direct_apply_issue("ZIP 압축 정보 오류", f"{info.filename} 압축 크기가 유효하지 않음", info.filename))
            elif info.file_size / max(1, info.compress_size) > SKIN_BUNDLE_MAX_COMPRESSION_RATIO:
                errors.append(
                    direct_apply_issue(
                        "ZIP 압축 비율 한도 초과",
                        f"{info.filename} 압축 해제 비율이 {SKIN_BUNDLE_MAX_COMPRESSION_RATIO}:1을 초과함",
                        info.filename,
                    )
                )
        total_size += max(0, int(info.file_size))

    if total_size > SKIN_BUNDLE_MAX_TOTAL_BYTES:
        errors.append(
            direct_apply_issue(
                "ZIP 한도 초과",
                f"압축 해제 기준 총 용량이 {SKIN_BUNDLE_MAX_TOTAL_BYTES // (1024 * 1024)}MB를 초과함",
                "zip.total_size",
            )
        )
    return member_map


def read_zip_json(
    zf: zipfile.ZipFile,
    member_map: dict[str, str],
    member_name: str,
    errors: list[dict[str, str]],
    field: str,
) -> dict[str, Any]:
    safe_name = safe_zip_member_name(member_name, field=field, errors=errors)
    if not safe_name:
        return {}
    actual_name = member_map.get(safe_name)
    if actual_name is None:
        errors.append(direct_apply_issue("파일 누락", f"ZIP에 {safe_name} 파일이 없음", field))
        return {}

    try:
        info = zf.getinfo(actual_name)
        if info.file_size > SKIN_BUNDLE_MAX_JSON_BYTES:
            errors.append(
                direct_apply_issue(
                    "JSON 한도 초과",
                    f"{safe_name} JSON 파일이 {SKIN_BUNDLE_MAX_JSON_BYTES // 1024}KB를 초과함",
                    field,
                )
            )
            return {}
        with zf.open(actual_name) as handle:
            raw_data = handle.read(SKIN_BUNDLE_MAX_JSON_BYTES + 1)
        if len(raw_data) > SKIN_BUNDLE_MAX_JSON_BYTES:
            errors.append(
                direct_apply_issue(
                    "JSON 한도 초과",
                    f"{safe_name} JSON 파일이 {SKIN_BUNDLE_MAX_JSON_BYTES // 1024}KB를 초과함",
                    field,
                )
            )
            return {}
        data = json.loads(raw_data.decode("utf-8-sig"), object_pairs_hook=strict_json_object_pairs)
    except Exception as exc:
        errors.append(direct_apply_issue("JSON 파싱 실패", f"{safe_name}: {exc}", field))
        return {}

    if not isinstance(data, dict):
        errors.append(direct_apply_issue("JSON 구조 오류", f"{safe_name} 최상위 값이 객체가 아님", field))
        return {}
    return data


def validate_skin_manifest_snapshot(manifest: dict[str, Any], errors: list[dict[str, str]], warnings: list[dict[str, str]]) -> None:
    schema_path = APP_DIR / "docs" / "skin_pack_schema_v1.json"
    if not schema_path.exists():
        warnings.append(
            direct_apply_issue(
                "스키마 스냅샷 없음",
                "docs/skin_pack_schema_v1.json을 찾을 수 없어 내장 검증만 수행함",
                "schema",
            )
        )

    if manifest.get("schema") != SKIN_BUNDLE_SCHEMA:
        errors.append(
            direct_apply_issue(
                "스키마 불일치",
                f"manifest.schema는 {SKIN_BUNDLE_SCHEMA}이어야 함",
                "manifest.schema",
            )
        )
    if not isinstance(manifest.get("settings"), dict):
        errors.append(direct_apply_issue("manifest 오류", "settings 객체가 필요함", "manifest.settings"))
    elif not str(manifest["settings"].get("preset", "")).strip():
        errors.append(direct_apply_issue("manifest 오류", "settings.preset이 필요함", "manifest.settings.preset"))

    patch = manifest.get("patch", {})
    if not isinstance(patch, dict):
        errors.append(direct_apply_issue("manifest 오류", "patch 객체가 필요함", "manifest.patch"))
    elif patch.get("schema") != SKIN_PATCH_SCHEMA:
        errors.append(
            direct_apply_issue(
                "패치 스키마 불일치",
                f"manifest.patch.schema는 {SKIN_PATCH_SCHEMA}이어야 함",
                "manifest.patch.schema",
            )
        )

    contract = manifest.get("contract", {})
    version = schema_version_value(contract if isinstance(contract, dict) else {}, 0)
    if version != LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION:
        errors.append(
            direct_apply_issue(
                "계약 버전 불일치",
                f"manifest.contract.schemaVersion은 {LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION}이어야 함",
                "manifest.contract.schemaVersion",
            )
        )

    compatibility = manifest.get("compatibility", {})
    if compatibility in (None, ""):
        compatibility = {}
    if not isinstance(compatibility, dict):
        errors.append(direct_apply_issue("호환성 정보 오류", "compatibility는 객체여야 함", "manifest.compatibility"))
        return
    launcher = compatibility.get("launcher", {})
    if launcher in (None, ""):
        launcher = {}
    if not isinstance(launcher, dict):
        errors.append(
            direct_apply_issue(
                "호환성 정보 오류",
                "compatibility.launcher는 객체여야 함",
                "manifest.compatibility.launcher",
            )
        )
        return

    current_version = semantic_version(APP_VERSION)
    min_raw = launcher.get("minVersion")
    max_raw = launcher.get("maxVersion")
    min_version = semantic_version(min_raw) if min_raw not in (None, "") else None
    max_version = semantic_version(max_raw) if max_raw not in (None, "") else None
    if min_raw not in (None, "") and min_version is None:
        errors.append(
            direct_apply_issue(
                "호환성 버전 오류",
                "compatibility.launcher.minVersion은 x.y.z 형식이어야 함",
                "manifest.compatibility.launcher.minVersion",
            )
        )
    if max_raw not in (None, "") and max_version is None:
        errors.append(
            direct_apply_issue(
                "호환성 버전 오류",
                "compatibility.launcher.maxVersion은 x.y.z 형식이거나 null이어야 함",
                "manifest.compatibility.launcher.maxVersion",
            )
        )
    if min_version is not None and max_version is not None and min_version > max_version:
        errors.append(
            direct_apply_issue(
                "호환성 범위 오류",
                "최소 런처 버전이 최대 런처 버전보다 큼",
                "manifest.compatibility.launcher",
            )
        )
    if current_version is not None and min_version is not None and current_version < min_version:
        errors.append(
            direct_apply_issue(
                "런처 버전 불일치",
                f"이 스킨은 런처 {min_raw} 이상이 필요함 (현재 {APP_VERSION})",
                "manifest.compatibility.launcher.minVersion",
            )
        )
    if current_version is not None and max_version is not None and current_version > max_version:
        errors.append(
            direct_apply_issue(
                "런처 버전 불일치",
                f"이 스킨은 런처 {max_raw} 이하만 지원함 (현재 {APP_VERSION})",
                "manifest.compatibility.launcher.maxVersion",
            )
        )


def validate_skin_patch_for_dry_run(
    patch: dict[str, Any],
    member_map: dict[str, str],
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> tuple[int, int]:
    if patch.get("schema") != SKIN_PATCH_SCHEMA:
        errors.append(
            direct_apply_issue(
                "패치 스키마 불일치",
                f"patch.schema는 {SKIN_PATCH_SCHEMA}이어야 함",
                "patch.schema",
            )
        )

    contract = patch.get("contract", {})
    version = schema_version_value(contract if isinstance(contract, dict) else {}, 0)
    if version != LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION:
        errors.append(
            direct_apply_issue(
                "계약 버전 불일치",
                f"patch.contract.schemaVersion은 {LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION}이어야 함",
                "patch.contract.schemaVersion",
            )
        )

    assets = patch.get("assets", {})
    if not isinstance(assets, dict):
        errors.append(direct_apply_issue("패치 오류", "assets 객체가 필요함", "patch.assets"))
        return 0, len(SKIN_BUNDLE_ASSET_KEYS)

    included_count = 0
    for key in SKIN_BUNDLE_ASSET_KEYS:
        raw_path = str(assets.get(key, "")).strip()
        if not raw_path:
            continue
        included_count += 1
        safe_name = safe_zip_member_name(raw_path, field=f"patch.assets.{key}", errors=errors)
        if safe_name and safe_name not in member_map:
            errors.append(
                direct_apply_issue(
                    "자산 누락",
                    f"{key} 자산 파일이 ZIP에 없음: {safe_name}",
                    f"patch.assets.{key}",
                )
            )

    settings = patch.get("settings", {})
    palette = patch.get("palette", {})
    ui = patch.get("ui", {})
    if not isinstance(settings, dict):
        errors.append(direct_apply_issue("패치 오류", "settings 객체가 필요함", "patch.settings"))
    if not isinstance(palette, dict):
        warnings.append(direct_apply_issue("패치 구조 확인", "palette가 객체가 아님", "patch.palette"))
    if not isinstance(ui, dict):
        warnings.append(direct_apply_issue("패치 구조 확인", "ui가 객체가 아님", "patch.ui"))

    return included_count, len(SKIN_BUNDLE_ASSET_KEYS) - included_count


def validate_skin_bundle_archive(
    zf: zipfile.ZipFile,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> tuple[dict[str, str], dict[str, Any], dict[str, Any], int, int]:
    member_map = validate_zip_limits(zf, errors)
    manifest = read_zip_json(zf, member_map, "skin_manifest.json", errors, "manifest")
    patch: dict[str, Any] = {}
    included_count = 0
    removed_count = len(SKIN_BUNDLE_ASSET_KEYS)

    if manifest:
        validate_skin_manifest_snapshot(manifest, errors, warnings)
        manifest_patch = manifest.get("patch", {})
        patch_path = ""
        if isinstance(manifest_patch, dict):
            patch_path = str(manifest_patch.get("path", "")).strip()
        if not patch_path and isinstance(manifest.get("settings"), dict):
            patch_path = str(manifest["settings"].get("patch_file", "")).strip()
        patch = read_zip_json(zf, member_map, patch_path, errors, "patch.path") if patch_path else {}
        if not patch_path:
            errors.append(direct_apply_issue("패치 경로 없음", "manifest.patch.path가 필요함", "manifest.patch.path"))
        if patch:
            included_count, removed_count = validate_skin_patch_for_dry_run(
                patch,
                member_map,
                errors,
                warnings,
            )
            references = collect_apply_references(
                manifest,
                patch,
                errors,
                set(member_map),
            )
            for reference in sorted(references):
                if reference not in member_map:
                    errors.append(
                        direct_apply_issue(
                            "적용 파일 누락",
                            f"ZIP에 적용 대상 파일이 없음: {reference}",
                            reference,
                        )
                    )

    return member_map, manifest, patch, included_count, removed_count


def skin_dry_run_diff(manifest: dict[str, Any], patch: dict[str, Any], app_dir: Path | None = None) -> list[dict[str, str]]:
    skin_path = (app_dir or APP_DIR) / "launcher_skin.json"
    current_exists = skin_path.exists()
    current = SkinSettings.load(skin_path)
    settings = manifest.get("settings", {}) if isinstance(manifest.get("settings"), dict) else {}
    patch_settings = patch.get("settings", {}) if isinstance(patch.get("settings"), dict) else {}
    patch_palette = patch.get("palette", {}) if isinstance(patch.get("palette"), dict) else {}

    values = {
        "name": str(patch.get("name") or manifest.get("name") or ""),
        "settings.preset": str(settings.get("preset") or patch_settings.get("preset") or ""),
        "settings.background_image": str(settings.get("background_image") or patch_settings.get("background_image") or ""),
        "settings.patch_file": str(settings.get("patch_file") or ""),
        "palette.accent": str(patch_palette.get("accent") or settings.get("accent") or patch_settings.get("accent") or ""),
    }
    current_values = {
        "name": "현재 런처 설정",
        "settings.preset": current.preset,
        "settings.background_image": current.background_image,
        "settings.patch_file": current.patch_file,
        "palette.accent": current.accent,
    }
    labels = {
        "name": "스킨 이름",
        "settings.preset": "프리셋",
        "settings.background_image": "배경 이미지",
        "settings.patch_file": "패치 파일",
        "palette.accent": "강조 색상",
    }
    baseline = "기준 설정 없음" if not current_exists else None
    return [
        {
            "field": field,
            "label": labels[field],
            "current": baseline or current_values[field],
            "next": next_value or "없음",
        }
        for field, next_value in values.items()
    ]


def build_skin_dry_run_payload(
    bundle_path: Path,
    manifest: dict[str, Any],
    patch: dict[str, Any],
    included_count: int,
    removed_count: int,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
    app_dir: Path | None = None,
) -> dict[str, Any]:
    status = "blocked" if errors else "warning" if warnings else "ready"
    patch_path = ""
    manifest_patch = manifest.get("patch", {})
    if isinstance(manifest_patch, dict):
        patch_path = str(manifest_patch.get("path", "")).strip()
    if not patch_path and isinstance(manifest.get("settings"), dict):
        patch_path = str(manifest["settings"].get("patch_file", "")).strip()

    return {
        "schema": DIRECT_APPLY_SCHEMA,
        "mode": "real",
        "status": status,
        "title": direct_apply_status_label(status),
        "summary": "dry-run 검증이 완료됨" if not errors else "dry-run 검증에서 차단 항목이 발견됨",
        "launcher": {
            "detected": True,
            "path": str(Path(sys.executable).resolve() if FROZEN else Path(__file__).resolve()),
            "version": APP_VERSION,
            "message": "Launcher dry-run completed without writing user data.",
        },
        "bundle": {
            "path": str(bundle_path),
            "slug": skin_profile_name_from_path(Path(patch_path or bundle_path.stem)),
            "schema": str(manifest.get("schema", "")),
            "patchSchema": str(patch.get("schema", "")),
            "patchPath": patch_path,
            "includedAssets": included_count,
            "removedAssets": removed_count,
        },
        "compatibility": {
            "ok": not errors,
            "launcherSchemaVersion": LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION,
            "bundleSchemaVersion": schema_version_value(manifest.get("contract", {}) if isinstance(manifest.get("contract"), dict) else {}, 0),
            "message": "Bundle is inside the launcher skin contract." if not errors else "Bundle is outside the launcher skin contract.",
        },
        "diff": skin_dry_run_diff(manifest, patch, app_dir),
        "backupPlan": {
            "required": True,
            "target": "launcher_skin.json",
            "willWrite": False,
            "message": "dry-run은 읽기 전용입니다. apply 단계에서만 백업 후 쓰기를 수행합니다.",
        },
        "reload": {
            "mode": "restart-required",
            "message": "현재 dry-run은 재시작 필요 안내를 기본값으로 반환합니다.",
        },
        "actions": {
            "dryRunAvailable": True,
            "applyAvailable": not errors,
            "exportZipAvailable": True,
        },
        "errors": errors,
        "warnings": warnings,
    }


def direct_apply_cli_app_dir() -> Path:
    override = os.environ.get("PCCAFE_LAUNCHER_APP_DIR", "").strip()
    if not override:
        return APP_DIR
    return Path(override).expanduser().resolve()


def skin_bundle_patch_reference(manifest: dict[str, Any]) -> str:
    manifest_patch = manifest.get("patch", {})
    if isinstance(manifest_patch, dict):
        patch_path = str(manifest_patch.get("path", "")).strip()
        if patch_path:
            return patch_path
    settings = manifest.get("settings", {})
    if isinstance(settings, dict):
        return str(settings.get("patch_file", "")).strip()
    return ""


def collect_apply_references(
    manifest: dict[str, Any],
    patch: dict[str, Any],
    errors: list[dict[str, str]],
    available_members: set[str] | None = None,
) -> set[str]:
    references: set[str] = set()
    casefold_references: dict[str, str] = {}

    def add_reference(value: Any, field: str, *, required: bool = False) -> None:
        raw = str(value or "").strip()
        if not raw:
            if required:
                errors.append(direct_apply_issue("적용 경로 없음", f"{field} 경로가 필요함", field))
            return
        safe_name = safe_zip_member_name(raw, field=field, errors=errors)
        if not safe_name:
            return
        if not safe_name.startswith("skins/"):
            errors.append(direct_apply_issue("적용 경로 오류", f"{field}는 skins/ 내부 경로여야 함: {safe_name}", field))
            return
        folded = safe_name.casefold()
        if folded in casefold_references and casefold_references[folded] != safe_name:
            errors.append(
                direct_apply_issue(
                    "적용 경로 대소문자 충돌",
                    f"Windows에서 같은 파일로 해석될 수 있는 적용 경로: {casefold_references[folded]} / {safe_name}",
                    field,
                )
            )
            return
        casefold_references[folded] = safe_name
        references.add(safe_name)

    settings = manifest.get("settings", {}) if isinstance(manifest.get("settings"), dict) else {}
    patch_settings = patch.get("settings", {}) if isinstance(patch.get("settings"), dict) else {}
    manifest_assets = manifest.get("assets", {}) if isinstance(manifest.get("assets"), dict) else {}
    manifest_files = manifest_assets.get("files", {}) if isinstance(manifest_assets.get("files"), dict) else {}
    required_assets = manifest_assets.get("required", [])
    patch_assets = patch.get("assets", {}) if isinstance(patch.get("assets"), dict) else {}

    add_reference(skin_bundle_patch_reference(manifest), "manifest.patch.path", required=True)
    add_reference(settings.get("background_image"), "manifest.settings.background_image")
    add_reference(patch_settings.get("background_image"), "patch.settings.background_image")

    required_keys: set[str] = set()
    if not isinstance(required_assets, list):
        errors.append(
            direct_apply_issue(
                "필수 자산 목록 오류",
                "manifest.assets.required는 문자열 배열이어야 함",
                "manifest.assets.required",
            )
        )
    else:
        for index, value in enumerate(required_assets):
            if not isinstance(value, str) or not value.strip():
                errors.append(
                    direct_apply_issue(
                        "필수 자산 목록 오류",
                        "manifest.assets.required에는 비어 있지 않은 문자열만 허용됨",
                        f"manifest.assets.required.{index}",
                    )
                )
                continue
            required_keys.add(value.strip())

    for key in sorted(required_keys):
        if key not in manifest_files or not str(manifest_files.get(key) or "").strip():
            errors.append(
                direct_apply_issue(
                    "필수 자산 매핑 누락",
                    f"필수 자산 키에 대응하는 파일 경로가 없음: {key}",
                    f"manifest.assets.files.{key}",
                )
            )

    for key, value in manifest_files.items():
        field = f"manifest.assets.files.{key}"
        raw = str(value or "").strip()
        if not raw:
            if key in required_keys:
                add_reference(raw, field, required=True)
            continue
        validation_errors: list[dict[str, str]] = []
        safe_name = safe_zip_member_name(raw, field=field, errors=validation_errors)
        errors.extend(validation_errors)
        if not safe_name:
            continue
        if key in required_keys or available_members is None or safe_name in available_members:
            add_reference(raw, field, required=key in required_keys)
    for key, value in patch_assets.items():
        add_reference(value, f"patch.assets.{key}")
    return references


def ensure_app_child_path(app_dir: Path, relative: str) -> Path:
    target_root = app_dir.resolve()
    destination = app_dir.joinpath(*PurePosixPath(relative).parts)
    resolved = destination.resolve()
    if resolved != target_root and target_root not in resolved.parents:
        raise ValueError(f"Unsafe apply path: {relative}")
    return destination


def atomic_write_json(path: Path, data: dict[str, Any], token: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f".{path.name}.{token}.tmp")
    try:
        with temp_path.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    except Exception:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prune_skin_backups(app_dir: Path) -> None:
    backup_root = app_dir / SKIN_APPLY_BACKUP_DIR_NAME
    if not backup_root.exists():
        return
    backups = [path for path in backup_root.iterdir() if path.is_dir()]
    backups.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    for old_backup in backups[SKIN_APPLY_BACKUP_RETENTION:]:
        shutil.rmtree(old_backup, ignore_errors=True)


def process_is_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if WINDOWS:
        process_query_limited_information = 0x1000
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        open_process = kernel32.OpenProcess
        open_process.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
        open_process.restype = ctypes.c_void_p
        close_handle = kernel32.CloseHandle
        close_handle.argtypes = (ctypes.c_void_p,)
        close_handle.restype = ctypes.c_int
        handle = open_process(process_query_limited_information, False, pid)
        if handle:
            close_handle(handle)
            return True
        return ctypes.get_last_error() == 5
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def skin_operation_lock_is_stale(lock_path: Path) -> bool:
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            pid = int(data.get("pid", 0))
            if pid > 0:
                return not process_is_running(pid)
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        pass
    try:
        age = datetime.now().timestamp() - lock_path.stat().st_mtime
    except OSError:
        return False
    return age > SKIN_OPERATION_LOCK_STALE_SECONDS


def acquire_skin_operation_lock(app_dir: Path, operation: str) -> Path:
    app_dir.mkdir(parents=True, exist_ok=True)
    lock_path = app_dir / SKIN_OPERATION_LOCK_NAME
    payload = {
        "operation": operation,
        "pid": os.getpid(),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }

    for _attempt in range(2):
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if skin_operation_lock_is_stale(lock_path):
                try:
                    lock_path.unlink()
                    continue
                except OSError:
                    pass
            raise RuntimeError("다른 스킨 적용/복구 작업이 진행 중입니다. 잠시 후 다시 시도하세요.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                lock_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        return lock_path
    raise RuntimeError("스킨 작업 잠금 파일을 만들 수 없습니다.")


def release_skin_operation_lock(lock_path: Path | None) -> None:
    if lock_path is None:
        return
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("pid") != os.getpid():
            return
    except Exception:
        return
    try:
        lock_path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def load_existing_skin_settings(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def build_apply_settings(manifest: dict[str, Any], patch: dict[str, Any], existing: dict[str, Any]) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    manifest_settings = manifest.get("settings", {})
    patch_settings = patch.get("settings", {})
    if isinstance(manifest_settings, dict):
        settings.update(manifest_settings)
    if isinstance(patch_settings, dict):
        settings.update(patch_settings)
    settings["patch_file"] = skin_bundle_patch_reference(manifest)

    updated = dict(existing)
    updated.update(settings)
    for key in SKIN_APPLY_PRESERVED_SETTING_KEYS:
        if key in existing:
            updated[key] = existing[key]
    updated[SCHEMA_VERSION_KEY] = SKIN_SETTINGS_SCHEMA_VERSION
    return updated


def apply_validated_skin_bundle(
    zf: zipfile.ZipFile,
    member_map: dict[str, str],
    manifest: dict[str, Any],
    patch: dict[str, Any],
    app_dir: Path,
) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    references = collect_apply_references(manifest, patch, errors, set(member_map))
    if errors:
        raise ValueError("; ".join(item["message"] for item in errors))

    missing = sorted(reference for reference in references if reference not in member_map)
    if missing:
        raise FileNotFoundError("Missing referenced skin files: " + ", ".join(missing))

    app_dir.mkdir(parents=True, exist_ok=True)
    token = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]
    backup_dir = app_dir / SKIN_APPLY_BACKUP_DIR_NAME / token
    backup_files_dir = backup_dir / "files"
    temp_extract_dir = app_dir / f".skin_apply_{token}"
    skin_path = app_dir / "launcher_skin.json"
    existing = load_existing_skin_settings(skin_path)
    written_files: list[str] = []
    backed_up_files: list[str] = []
    backup_file_hashes: dict[str, str] = {}
    preexisting_references: set[str] = set()

    backup_dir.mkdir(parents=True, exist_ok=True)
    json_backup_hash = ""
    if skin_path.exists():
        json_backup = backup_dir / "launcher_skin.json"
        shutil.copy2(skin_path, json_backup)
        json_backup_hash = file_sha256(json_backup)

    try:
        for reference in sorted(references):
            destination = ensure_app_child_path(app_dir, reference)
            if destination.exists():
                preexisting_references.add(reference)
                backup_destination = backup_files_dir.joinpath(*PurePosixPath(reference).parts)
                backup_destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(destination, backup_destination)
                backed_up_files.append(reference)
                backup_file_hashes[reference] = file_sha256(backup_destination)

            temp_destination = temp_extract_dir.joinpath(*PurePosixPath(reference).parts)
            temp_destination.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member_map[reference]) as source, temp_destination.open("wb") as output:
                shutil.copyfileobj(source, output)

        for reference in sorted(references):
            temp_destination = temp_extract_dir.joinpath(*PurePosixPath(reference).parts)
            destination = ensure_app_child_path(app_dir, reference)
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temp_destination, destination)
            written_files.append(reference)

        updated_settings = build_apply_settings(manifest, patch, existing)
        atomic_write_json(skin_path, updated_settings, token)
        written_file_hashes = {
            reference: file_sha256(ensure_app_child_path(app_dir, reference))
            for reference in written_files
            if ensure_app_child_path(app_dir, reference).exists()
        }
        metadata = {
            "token": token,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "skin_path": str(skin_path),
            "written_files": written_files,
            "backed_up_files": backed_up_files,
            "written_file_hashes": written_file_hashes,
            "backup_file_hashes": backup_file_hashes,
            "json_backup": str(backup_dir / "launcher_skin.json") if (backup_dir / "launcher_skin.json").exists() else "",
            "json_backup_hash": json_backup_hash,
        }
        atomic_write_json(backup_dir / "metadata.json", metadata, token)
        prune_skin_backups(app_dir)
        return {
            "token": token,
            "backup_dir": backup_dir,
            "skin_path": skin_path,
            "written_files": written_files,
            "backed_up_files": backed_up_files,
        }
    except Exception as apply_error:
        rollback_errors: list[str] = []
        json_backup = backup_dir / "launcher_skin.json"
        try:
            if json_backup.exists():
                shutil.copy2(json_backup, skin_path)
            elif skin_path.exists():
                skin_path.unlink()
        except Exception as exc:
            rollback_errors.append(f"launcher_skin.json: {exc}")

        for reference in reversed(written_files):
            destination = ensure_app_child_path(app_dir, reference)
            backup_destination = backup_files_dir.joinpath(*PurePosixPath(reference).parts)
            try:
                if reference in preexisting_references and backup_destination.exists():
                    shutil.copy2(backup_destination, destination)
                elif destination.exists():
                    destination.unlink()
            except Exception as exc:
                rollback_errors.append(f"{reference}: {exc}")

        if rollback_errors:
            details = "; ".join(rollback_errors)
            raise RuntimeError(f"Skin apply failed and rollback was incomplete: {details}") from apply_error
        shutil.rmtree(backup_dir, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(temp_extract_dir, ignore_errors=True)


def safe_skin_backup_token(token: str, errors: list[dict[str, str]]) -> str:
    value = str(token or "").strip()
    if not value:
        errors.append(direct_apply_issue("롤백 토큰 없음", "--restore-skin에는 백업 토큰이 필요합니다.", "cli"))
        return ""
    if not SKIN_APPLY_BACKUP_TOKEN_RE.match(value):
        errors.append(direct_apply_issue("롤백 토큰 오류", "허용된 백업 토큰 형식이 아닙니다.", "token"))
        return ""
    return value


def resolve_skin_backup_dir(app_dir: Path, token: str, errors: list[dict[str, str]]) -> Path | None:
    safe_token = safe_skin_backup_token(token, errors)
    if not safe_token:
        return None
    backup_root = (app_dir / SKIN_APPLY_BACKUP_DIR_NAME).resolve()
    backup_dir = (backup_root / safe_token).resolve()
    if backup_dir != backup_root and backup_root not in backup_dir.parents:
        errors.append(direct_apply_issue("롤백 경로 오류", "백업 폴더가 런처 백업 범위를 벗어났습니다.", "token"))
        return None
    if not backup_dir.exists() or not backup_dir.is_dir():
        errors.append(direct_apply_issue("백업 없음", f"백업 토큰을 찾을 수 없습니다: {safe_token}", "token"))
        return None
    return backup_dir


def load_skin_backup_metadata(backup_dir: Path, errors: list[dict[str, str]]) -> dict[str, Any]:
    metadata_path = backup_dir / "metadata.json"
    if not metadata_path.exists():
        errors.append(direct_apply_issue("백업 메타데이터 없음", "metadata.json을 찾을 수 없습니다.", "metadata"))
        return {}
    try:
        data = json.loads(metadata_path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(direct_apply_issue("백업 메타데이터 오류", str(exc), "metadata"))
        return {}
    if not isinstance(data, dict):
        errors.append(direct_apply_issue("백업 메타데이터 오류", "metadata.json 최상위 값이 객체가 아닙니다.", "metadata"))
        return {}
    return data


def validated_skin_references(values: list[Any], errors: list[dict[str, str]], field: str) -> set[str]:
    references: set[str] = set()
    casefold_references: dict[str, str] = {}
    for value in values:
        safe_name = safe_zip_member_name(str(value or ""), field=field, errors=errors)
        if not safe_name:
            continue
        if not safe_name.startswith("skins/"):
            errors.append(direct_apply_issue("복구 경로 오류", f"{field}는 skins/ 내부 경로여야 합니다: {safe_name}", field))
            continue
        folded = safe_name.casefold()
        if folded in casefold_references and casefold_references[folded] != safe_name:
            errors.append(
                direct_apply_issue(
                    "복구 경로 대소문자 충돌",
                    f"Windows에서 같은 파일로 해석될 수 있는 복구 경로: {casefold_references[folded]} / {safe_name}",
                    field,
                )
            )
            continue
        casefold_references[folded] = safe_name
        references.add(safe_name)
    return references


def validate_skin_backup_contents(
    backup_dir: Path,
    backed_up_references: set[str],
    backup_file_hashes: dict[str, Any],
    json_backup_declared: bool,
    json_backup_hash: str,
    errors: list[dict[str, str]],
) -> None:
    sha256_pattern = re.compile(r"^[0-9a-f]{64}$")
    for reference in sorted(backed_up_references):
        backup_path = backup_dir / "files" / Path(*PurePosixPath(reference).parts)
        expected_hash = str(backup_file_hashes.get(reference, "") or "").lower()
        if not sha256_pattern.fullmatch(expected_hash):
            errors.append(
                direct_apply_issue(
                    "백업 해시 누락",
                    f"백업 파일의 SHA-256이 유효하지 않음: {reference}",
                    f"metadata.backup_file_hashes.{reference}",
                )
            )
            continue
        if backup_path.is_symlink() or not backup_path.is_file():
            errors.append(direct_apply_issue("백업 파일 누락", f"복구할 백업 파일이 없음: {reference}", reference))
            continue
        if file_sha256(backup_path).lower() != expected_hash:
            errors.append(direct_apply_issue("백업 파일 변조됨", f"백업 파일의 SHA-256이 일치하지 않음: {reference}", reference))

    json_backup = backup_dir / "launcher_skin.json"
    normalized_json_hash = str(json_backup_hash or "").lower()
    if json_backup_declared:
        if not sha256_pattern.fullmatch(normalized_json_hash):
            errors.append(
                direct_apply_issue(
                    "JSON 백업 해시 누락",
                    "launcher_skin.json 백업의 SHA-256이 유효하지 않음",
                    "metadata.json_backup_hash",
                )
            )
        elif json_backup.is_symlink() or not json_backup.is_file():
            errors.append(direct_apply_issue("JSON 백업 누락", "launcher_skin.json 백업 파일이 없음", "metadata.json_backup"))
        elif file_sha256(json_backup).lower() != normalized_json_hash:
            errors.append(
                direct_apply_issue(
                    "JSON 백업 변조됨",
                    "launcher_skin.json 백업의 SHA-256이 일치하지 않음",
                    "metadata.json_backup_hash",
                )
            )
    elif json_backup.exists() or normalized_json_hash:
        errors.append(
            direct_apply_issue(
                "JSON 백업 메타데이터 불일치",
                "launcher_skin.json 백업 선언과 실제 파일이 일치하지 않음",
                "metadata.json_backup",
            )
        )


def backup_current_skin_state(
    app_dir: Path,
    references: set[str],
    *,
    operation: str,
    source_token: str = "",
) -> dict[str, Any]:
    token = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]
    backup_dir = app_dir / SKIN_APPLY_BACKUP_DIR_NAME / token
    backup_files_dir = backup_dir / "files"
    skin_path = app_dir / "launcher_skin.json"
    backed_up_files: list[str] = []
    written_file_hashes: dict[str, str] = {}
    backup_file_hashes: dict[str, str] = {}

    backup_dir.mkdir(parents=True, exist_ok=True)
    json_backup_hash = ""
    if skin_path.exists():
        json_backup = backup_dir / "launcher_skin.json"
        shutil.copy2(skin_path, json_backup)
        json_backup_hash = file_sha256(json_backup)

    for reference in sorted(references):
        destination = ensure_app_child_path(app_dir, reference)
        if not destination.exists():
            continue
        backup_destination = backup_files_dir.joinpath(*PurePosixPath(reference).parts)
        backup_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(destination, backup_destination)
        backed_up_files.append(reference)
        written_file_hashes[reference] = file_sha256(destination)
        backup_file_hashes[reference] = file_sha256(backup_destination)

    metadata = {
        "token": token,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "operation": operation,
        "source_token": source_token,
        "skin_path": str(skin_path),
        "written_files": sorted(references),
        "backed_up_files": backed_up_files,
        "written_file_hashes": written_file_hashes,
        "backup_file_hashes": backup_file_hashes,
        "json_backup": str(backup_dir / "launcher_skin.json") if (backup_dir / "launcher_skin.json").exists() else "",
        "json_backup_hash": json_backup_hash,
    }
    atomic_write_json(backup_dir / "metadata.json", metadata, token)
    return {
        "token": token,
        "backup_dir": backup_dir,
        "skin_path": skin_path,
        "backed_up_files": backed_up_files,
    }


def validate_restore_current_state(
    app_dir: Path,
    backup_dir: Path,
    references: set[str],
    backed_up_references: set[str],
    written_file_hashes: dict[str, Any],
    errors: list[dict[str, str]],
) -> None:
    for reference in sorted(references):
        destination = ensure_app_child_path(app_dir, reference)
        backup_destination = backup_dir / "files" / Path(*PurePosixPath(reference).parts)
        if reference in backed_up_references and backup_destination.is_symlink():
            errors.append(direct_apply_issue("백업 파일 오류", f"심볼릭 링크 백업 파일은 복구하지 않습니다: {reference}", reference))
            continue
        if destination.is_symlink():
            errors.append(direct_apply_issue("복구 대상 오류", f"심볼릭 링크는 복구 대상으로 처리하지 않습니다: {reference}", reference))
            continue
        if not destination.exists():
            continue
        if not destination.is_file():
            errors.append(direct_apply_issue("복구 대상 오류", f"파일이 아닌 경로는 복구 대상으로 처리하지 않습니다: {reference}", reference))
            continue

        current_hash = file_sha256(destination)
        applied_hash = str(written_file_hashes.get(reference, "") or "")
        if applied_hash and current_hash == applied_hash:
            continue

        if reference in backed_up_references and backup_destination.exists() and current_hash == file_sha256(backup_destination):
            continue

        errors.append(
            direct_apply_issue(
                "복구 대상 변경됨",
                f"적용 후 사용자가 수정했을 가능성이 있어 자동 복구를 차단합니다: {reference}",
                reference,
            )
        )


def restore_skin_backup(token: str, app_dir: Path) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    backup_dir = resolve_skin_backup_dir(app_dir, token, errors)
    if backup_dir is None:
        return None, errors

    metadata = load_skin_backup_metadata(backup_dir, errors)
    if errors:
        return None, errors

    written_files = metadata.get("written_files", [])
    backed_up_files = metadata.get("backed_up_files", [])
    if not isinstance(written_files, list):
        errors.append(direct_apply_issue("백업 메타데이터 오류", "written_files는 배열이어야 합니다.", "metadata.written_files"))
        written_files = []
    if not isinstance(backed_up_files, list):
        errors.append(direct_apply_issue("백업 메타데이터 오류", "backed_up_files는 배열이어야 합니다.", "metadata.backed_up_files"))
        backed_up_files = []
    written_file_hashes = metadata.get("written_file_hashes", {})
    if not isinstance(written_file_hashes, dict):
        errors.append(direct_apply_issue("백업 메타데이터 오류", "written_file_hashes는 객체여야 합니다.", "metadata.written_file_hashes"))
        written_file_hashes = {}
    backup_file_hashes = metadata.get("backup_file_hashes", {})
    if not isinstance(backup_file_hashes, dict):
        errors.append(direct_apply_issue("백업 메타데이터 오류", "backup_file_hashes는 객체여야 합니다.", "metadata.backup_file_hashes"))
        backup_file_hashes = {}
    json_backup_declared = bool(str(metadata.get("json_backup", "") or "").strip())
    json_backup_hash = str(metadata.get("json_backup_hash", "") or "")

    restore_references = validated_skin_references(
        [*written_files, *backed_up_files],
        errors,
        "metadata.files",
    )
    backed_up_reference_set = validated_skin_references(backed_up_files, errors, "metadata.backed_up_files")
    if errors:
        return None, errors

    validate_skin_backup_contents(
        backup_dir,
        backed_up_reference_set,
        backup_file_hashes,
        json_backup_declared,
        json_backup_hash,
        errors,
    )
    if errors:
        return None, errors

    validate_restore_current_state(
        app_dir,
        backup_dir,
        restore_references,
        backed_up_reference_set,
        written_file_hashes,
        errors,
    )
    if errors:
        return None, errors

    app_dir.mkdir(parents=True, exist_ok=True)
    pre_restore_backup = backup_current_skin_state(
        app_dir,
        restore_references,
        operation="restore-preimage",
        source_token=str(token),
    )
    skin_path = app_dir / "launcher_skin.json"
    restored_files: list[str] = []
    deleted_files: list[str] = []
    json_backup = backup_dir / "launcher_skin.json"

    try:
        if json_backup.exists():
            shutil.copy2(json_backup, skin_path)
        elif skin_path.exists():
            skin_path.unlink()

        for reference in sorted(restore_references):
            destination = ensure_app_child_path(app_dir, reference)
            backup_destination = backup_dir / "files" / Path(*PurePosixPath(reference).parts)
            if reference in backed_up_reference_set and backup_destination.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_destination, destination)
                restored_files.append(reference)
            elif destination.exists():
                destination.unlink()
                deleted_files.append(reference)
        prune_skin_backups(app_dir)
    except Exception:
        preimage_dir = pre_restore_backup["backup_dir"]
        preimage_json = preimage_dir / "launcher_skin.json"
        if preimage_json.exists():
            shutil.copy2(preimage_json, skin_path)
        elif skin_path.exists():
            skin_path.unlink()
        for reference in sorted(restore_references):
            destination = ensure_app_child_path(app_dir, reference)
            preimage_file = preimage_dir / "files" / Path(*PurePosixPath(reference).parts)
            try:
                if preimage_file.exists():
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(preimage_file, destination)
                elif destination.exists():
                    destination.unlink()
            except Exception:
                pass
        raise

    return {
        "token": str(token),
        "backup_dir": backup_dir,
        "pre_restore_backup": pre_restore_backup,
        "skin_path": skin_path,
        "restored_files": restored_files,
        "deleted_files": deleted_files,
    }, errors


def build_skin_restore_payload(
    token: str,
    app_dir: Path,
    errors: list[dict[str, str]],
    restore_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    status = "blocked" if errors else "ready"
    payload = {
        "schema": DIRECT_APPLY_SCHEMA,
        "mode": "real",
        "status": status,
        "title": direct_apply_status_label(status),
        "summary": "스킨 복구 완료" if not errors else "스킨 복구 차단",
        "launcher": {
            "detected": True,
            "path": str(Path(__file__).resolve()),
            "version": APP_VERSION,
            "message": "Launcher restore command completed.",
        },
        "bundle": {
            "path": "",
            "slug": "restore",
            "schema": "",
            "patchSchema": "",
            "patchPath": "",
            "includedAssets": 0,
            "removedAssets": 0,
        },
        "compatibility": {
            "ok": not errors,
            "launcherSchemaVersion": LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION,
            "bundleSchemaVersion": LAUNCHER_SKIN_CONTRACT_SCHEMA_VERSION,
            "message": "Backup token is restorable." if not errors else "Backup token could not be restored.",
        },
        "diff": [],
        "backupPlan": {
            "required": True,
            "target": "launcher_skin.json",
            "willWrite": not errors,
            "message": "복구 전 현재 상태를 새 백업으로 보존합니다.",
        },
        "reload": {
            "mode": "restart-required",
            "message": "실행 중인 런처를 다시 열어 복구된 스킨을 확인하세요.",
        },
        "actions": {
            "dryRunAvailable": True,
            "applyAvailable": False,
            "restoreAvailable": not errors,
            "exportZipAvailable": True,
        },
        "errors": errors,
        "warnings": [],
        "restored": bool(restore_result and not errors),
        "restore": {
            "sourceToken": token,
            "filesRestored": len(restore_result["restored_files"]) if restore_result else 0,
            "filesDeleted": len(restore_result["deleted_files"]) if restore_result else 0,
        },
        "backup": {
            "created": bool(restore_result),
            "path": str(restore_result["pre_restore_backup"]["backup_dir"]) if restore_result else "",
            "skinSettingsPath": str(app_dir / "launcher_skin.json"),
            "filesBackedUp": len(restore_result["pre_restore_backup"]["backed_up_files"]) if restore_result else 0,
        },
        "rollback": {
            "available": bool(restore_result),
            "token": restore_result["pre_restore_backup"]["token"] if restore_result else "",
            "message": "복구 직전 상태로 되돌리려면 이 새 토큰을 사용할 수 있습니다." if restore_result else "",
        },
    }
    return payload


def run_skin_dry_run(bundle_arg: str, app_dir: Path | None = None) -> int:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    bundle_path = Path(bundle_arg).expanduser()
    if not bundle_path.is_absolute():
        bundle_path = (Path.cwd() / bundle_path).resolve()
    else:
        bundle_path = bundle_path.resolve()

    manifest: dict[str, Any] = {}
    patch: dict[str, Any] = {}
    included_count = 0
    removed_count = len(SKIN_BUNDLE_ASSET_KEYS)

    if not bundle_path.exists() or not bundle_path.is_file():
        errors.append(direct_apply_issue("파일 없음", f"스킨 번들을 찾을 수 없음: {bundle_path}", "bundle.path"))
    else:
        try:
            with zipfile.ZipFile(bundle_path) as zf:
                _member_map, manifest, patch, included_count, removed_count = validate_skin_bundle_archive(
                    zf,
                    errors,
                    warnings,
                )
        except zipfile.BadZipFile:
            errors.append(direct_apply_issue("ZIP 오류", "유효한 ZIP 파일이 아님", "bundle.path"))
        except Exception as exc:
            errors.append(direct_apply_issue("dry-run 오류", str(exc), "bundle.path"))

    payload = build_skin_dry_run_payload(
        bundle_path,
        manifest,
        patch,
        included_count,
        removed_count,
        errors,
        warnings,
        app_dir,
    )
    direct_apply_json_response(payload)
    return 1 if errors else 0


def run_skin_apply(bundle_arg: str, app_dir: Path | None = None) -> int:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    bundle_path = Path(bundle_arg).expanduser()
    target_app_dir = app_dir or APP_DIR
    if not bundle_path.is_absolute():
        bundle_path = (Path.cwd() / bundle_path).resolve()
    else:
        bundle_path = bundle_path.resolve()

    manifest: dict[str, Any] = {}
    patch: dict[str, Any] = {}
    included_count = 0
    removed_count = len(SKIN_BUNDLE_ASSET_KEYS)
    apply_result: dict[str, Any] | None = None
    lock_path: Path | None = None

    if not bundle_path.exists() or not bundle_path.is_file():
        errors.append(direct_apply_issue("파일 없음", f"스킨 번들을 찾을 수 없음: {bundle_path}", "bundle.path"))
    else:
        try:
            with zipfile.ZipFile(bundle_path) as zf:
                member_map, manifest, patch, included_count, removed_count = validate_skin_bundle_archive(
                    zf,
                    errors,
                    warnings,
                )
                if not errors:
                    lock_path = acquire_skin_operation_lock(target_app_dir, "apply")
                    apply_result = apply_validated_skin_bundle(
                        zf,
                        member_map,
                        manifest,
                        patch,
                        target_app_dir,
                    )
        except zipfile.BadZipFile:
            errors.append(direct_apply_issue("ZIP 오류", "유효한 ZIP 파일이 아님", "bundle.path"))
        except Exception as exc:
            errors.append(direct_apply_issue("apply 오류", str(exc), "apply"))
        finally:
            release_skin_operation_lock(lock_path)

    payload = build_skin_dry_run_payload(
        bundle_path,
        manifest,
        patch,
        included_count,
        removed_count,
        errors,
        warnings,
        target_app_dir,
    )
    payload["applied"] = bool(apply_result and not errors)
    payload["actions"]["applyAvailable"] = not errors
    if apply_result and not errors:
        payload["summary"] = "스킨 적용이 완료됨"
        payload["install"] = {
            "targetDir": str(target_app_dir),
            "filesWritten": len(apply_result["written_files"]),
            "filesBackedUp": len(apply_result["backed_up_files"]),
            "writtenFiles": apply_result["written_files"],
        }
        payload["backup"] = {
            "created": True,
            "path": str(apply_result["backup_dir"]),
            "skinSettingsPath": str(apply_result["skin_path"]),
            "filesBackedUp": len(apply_result["backed_up_files"]),
        }
        payload["rollback"] = {
            "available": True,
            "token": apply_result["token"],
            "message": "이 토큰으로 --restore-skin 복구를 실행할 수 있습니다.",
        }
        payload["reload"] = {
            "mode": "restart-required",
            "message": "실행 중인 런처는 재시작 후 새 스킨을 확실히 반영합니다.",
        }
    else:
        payload["backup"] = {
            "created": False,
            "path": "",
            "skinSettingsPath": str(target_app_dir / "launcher_skin.json"),
            "filesBackedUp": 0,
        }
        payload["rollback"] = {
            "available": False,
            "token": "",
            "message": "적용이 완료되지 않아 롤백 토큰이 없습니다.",
        }

    direct_apply_json_response(payload)
    return 1 if errors else 0


def run_skin_restore(token_arg: str, app_dir: Path | None = None) -> int:
    target_app_dir = app_dir or APP_DIR
    restore_result: dict[str, Any] | None = None
    errors: list[dict[str, str]] = []
    lock_path: Path | None = None
    try:
        lock_path = acquire_skin_operation_lock(target_app_dir, "restore")
        restore_result, errors = restore_skin_backup(token_arg, target_app_dir)
    except Exception as exc:
        errors.append(direct_apply_issue("복구 오류", str(exc), "restore"))
    finally:
        release_skin_operation_lock(lock_path)

    payload = build_skin_restore_payload(token_arg, target_app_dir, errors, restore_result)
    direct_apply_json_response(payload)
    return 1 if errors else 0


def handle_direct_apply_cli(args: list[str]) -> int | None:
    if "--restore-skin" in args:
        index = args.index("--restore-skin")
        if index + 1 >= len(args):
            errors = [direct_apply_issue("인자 누락", "--restore-skin에는 백업 토큰이 필요합니다.", "cli")]
            payload = build_skin_restore_payload("", direct_apply_cli_app_dir(), errors, None)
            direct_apply_json_response(payload)
            return 2
        return run_skin_restore(args[index + 1], direct_apply_cli_app_dir())

    if "--apply-skin" in args:
        index = args.index("--apply-skin")
        if index + 1 >= len(args):
            errors = [direct_apply_issue("인자 누락", "--apply-skin에는 ZIP 경로가 필요합니다.", "cli")]
            payload = build_skin_dry_run_payload(
                Path(""),
                {},
                {},
                0,
                len(SKIN_BUNDLE_ASSET_KEYS),
                errors,
                [],
                direct_apply_cli_app_dir(),
            )
            payload["applied"] = False
            direct_apply_json_response(payload)
            return 2
        return run_skin_apply(args[index + 1], direct_apply_cli_app_dir())

    if "--dry-run-skin" not in args:
        return None

    index = args.index("--dry-run-skin")
    if index + 1 >= len(args):
        errors = [direct_apply_issue("인자 누락", "--dry-run-skin에는 ZIP 경로가 필요합니다.", "cli")]
        payload = build_skin_dry_run_payload(
            Path(""),
            {},
            {},
            0,
            len(SKIN_BUNDLE_ASSET_KEYS),
            errors,
            [],
            direct_apply_cli_app_dir(),
        )
        direct_apply_json_response(payload)
        return 2
    return run_skin_dry_run(args[index + 1], direct_apply_cli_app_dir())


def launcher_icon_path() -> Path | None:
    for candidate in APP_ICON_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


def launcher_icon() -> QIcon:
    path = launcher_icon_path()
    if path is None:
        return QIcon()
    return QIcon(str(path))


def apply_launcher_icon(app: QApplication | None, window: QWidget | None = None) -> None:
    if app is None:
        return
    icon = launcher_icon()
    if icon.isNull():
        return
    app.setWindowIcon(icon)
    if window is not None:
        window.setWindowIcon(icon)


def single_instance_server_name() -> str:
    user = os.environ.get("USERNAME") or os.environ.get("USER") or "default"
    material = f"{APP_DISPLAY_TITLE}|{APP_DIR}|{user}".encode("utf-8", errors="ignore")
    suffix = hashlib.sha1(material).hexdigest()[:16]
    return f"{SINGLE_INSTANCE_SERVER_NAME}-{suffix}"


class SingleInstanceGuard(QObject):
    activation_requested = Signal()

    def __init__(self, server_name: str) -> None:
        super().__init__()
        self.server_name = server_name
        self.server = QLocalServer(self)
        self.pending_sockets: dict[int, QLocalSocket] = {}
        self.pending_payloads: dict[int, bytearray] = {}

    def start(self) -> bool:
        notify_status = self._notify_existing_instance()
        if notify_status == "notified":
            return False
        if notify_status == "stale":
            QLocalServer.removeServer(self.server_name)
        if self._listen():
            return True
        notify_status = self._notify_existing_instance()
        if notify_status == "notified":
            return False
        if notify_status != "stale":
            return False
        QLocalServer.removeServer(self.server_name)
        return self._listen()

    def close(self) -> None:
        if self.server.isListening():
            self.server.close()
        QLocalServer.removeServer(self.server_name)

    def _listen(self) -> bool:
        if self.server.listen(self.server_name):
            self.server.newConnection.connect(self._handle_new_connection)
            return True
        return False

    def _notify_existing_instance(self) -> str:
        socket = QLocalSocket()
        socket.connectToServer(self.server_name)
        if not socket.waitForConnected(350):
            error = socket.error()
            socket.abort()
            stale_errors = {
                QLocalSocket.LocalSocketError.ConnectionRefusedError,
                QLocalSocket.LocalSocketError.ServerNotFoundError,
            }
            return "stale" if error in stale_errors else "unreachable"
        socket.write(SINGLE_INSTANCE_ACTIVATE_MESSAGE)
        socket.flush()
        socket.waitForBytesWritten(350)
        socket.disconnectFromServer()
        return "notified"

    def _handle_new_connection(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            if socket is None:
                continue
            key = id(socket)
            self.pending_sockets[key] = socket
            self.pending_payloads[key] = bytearray()
            socket.readyRead.connect(lambda current=socket: self._consume_activation_socket(current))
            socket.disconnected.connect(lambda current=socket: self._discard_activation_socket(current))
            QTimer.singleShot(700, lambda current=socket: self._discard_activation_socket(current))
            if socket.bytesAvailable():
                self._consume_activation_socket(socket)

    def _consume_activation_socket(self, socket: QLocalSocket) -> None:
        key = id(socket)
        payload = self.pending_payloads.setdefault(key, bytearray())
        payload.extend(bytes(socket.read(64)))
        if b"\n" not in payload and len(payload) < 64:
            return
        message = bytes(payload).splitlines()[0].strip()
        if message == SINGLE_INSTANCE_ACTIVATE_TOKEN:
            QTimer.singleShot(0, self.activation_requested.emit)
        self._discard_activation_socket(socket)

    def _discard_activation_socket(self, socket: QLocalSocket) -> None:
        key = id(socket)
        if key not in self.pending_sockets and key not in self.pending_payloads:
            return
        self.pending_sockets.pop(key, None)
        self.pending_payloads.pop(key, None)
        if socket.state() != QLocalSocket.LocalSocketState.UnconnectedState:
            socket.disconnectFromServer()
        socket.deleteLater()


def configure_windows_app_id() -> None:
    if not WINDOWS:
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Codex.PcCafeLauncher")
    except Exception:
        pass


def startup_folder() -> Path | None:
    if not WINDOWS:
        return None
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def startup_script_path() -> Path | None:
    folder = startup_folder()
    if folder is None:
        return None
    return folder / STARTUP_SCRIPT_NAME


def vbs_string(value: str | Path) -> str:
    return str(value).replace('"', '""')


def startup_command() -> str:
    if FROZEN:
        return f'"{Path(sys.executable)}"'

    executable = Path(sys.executable)
    pythonw = executable.with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else executable
    return f'"{runner}" "{APP_DIR / "main.py"}"'


def is_startup_enabled() -> bool:
    path = startup_script_path()
    return bool(path and path.exists())


def set_startup_enabled(enabled: bool) -> None:
    path = startup_script_path()
    if path is None:
        raise OSError("Windows startup folder is not available.")

    if enabled:
        command = startup_command()
        content = (
            'Set shell = CreateObject("WScript.Shell")\n'
            f'shell.CurrentDirectory = "{vbs_string(APP_DIR)}"\n'
            f'shell.Run "{vbs_string(command)}", 0, False\n'
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-16")
    elif path.exists():
        path.unlink()


def unescape_vdf(value: str) -> str:
    return value.replace(r"\\", "\\").replace(r"\"", '"')


def tokenize_vdf(text: str) -> list[str]:
    text = re.sub(r"//.*", "", text)
    tokens: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char.isspace():
            index += 1
            continue
        if char in "{}":
            tokens.append(char)
            index += 1
            continue
        if char == '"':
            index += 1
            value = []
            while index < len(text):
                if text[index] == "\\" and index + 1 < len(text):
                    value.append(text[index : index + 2])
                    index += 2
                    continue
                if text[index] == '"':
                    index += 1
                    break
                value.append(text[index])
                index += 1
            tokens.append(unescape_vdf("".join(value)))
            continue

        start = index
        while index < len(text) and not text[index].isspace() and text[index] not in "{}":
            index += 1
        tokens.append(text[start:index])
    return tokens


def parse_vdf(text: str) -> dict[str, Any]:
    tokens = tokenize_vdf(text)
    index = 0

    def parse_object(stop_at_brace: bool = False) -> dict[str, Any]:
        nonlocal index
        result: dict[str, Any] = {}
        while index < len(tokens):
            token = tokens[index]
            index += 1
            if token == "}":
                if stop_at_brace:
                    break
                continue
            if token == "{":
                continue

            key = token
            if index < len(tokens) and tokens[index] == "{":
                index += 1
                result[key] = parse_object(True)
            elif index < len(tokens):
                result[key] = tokens[index]
                index += 1
            else:
                result[key] = ""
        return result

    return parse_object(False)


def registry_steam_path() -> Path | None:
    if not WINDOWS or winreg is None:
        return None

    keys = [
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Valve\Steam"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Valve\Steam"),
    ]
    names = ["SteamPath", "InstallPath"]

    for root, subkey in keys:
        try:
            with winreg.OpenKey(root, subkey) as key:
                for name in names:
                    try:
                        value, _ = winreg.QueryValueEx(key, name)
                        if value and Path(value).exists():
                            return Path(value)
                    except OSError:
                        continue
        except OSError:
            continue

    return None


def candidate_steam_roots() -> list[Path]:
    candidates: list[Path] = []
    registry_path = registry_steam_path()
    if registry_path:
        candidates.append(registry_path)

    for env_name in ["ProgramFiles(x86)", "ProgramFiles"]:
        root = os.environ.get(env_name)
        if root:
            candidates.append(Path(root) / "Steam")

    seen: set[str] = set()
    roots: list[Path] = []
    for candidate in candidates:
        resolved = candidate.expanduser()
        key = str(resolved).lower()
        if key not in seen and resolved.exists():
            seen.add(key)
            roots.append(resolved)
    return roots


def steam_library_paths(steam_root: Path) -> list[Path]:
    libraries = [steam_root]
    library_files = [
        steam_root / "steamapps" / "libraryfolders.vdf",
        steam_root / "config" / "libraryfolders.vdf",
    ]

    for library_file in library_files:
        if not library_file.exists():
            continue
        try:
            data = parse_vdf(library_file.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue

        folders = data.get("libraryfolders", data)
        if not isinstance(folders, dict):
            continue

        for value in folders.values():
            path_value = ""
            if isinstance(value, dict):
                path_value = str(value.get("path", ""))
            elif isinstance(value, str):
                path_value = value

            if path_value:
                library_path = Path(path_value)
                if library_path.exists():
                    libraries.append(library_path)

    seen: set[str] = set()
    result: list[Path] = []
    for library in libraries:
        key = str(library).lower()
        if key not in seen and (library / "steamapps").exists():
            seen.add(key)
            result.append(library)
    return result


def find_steam_icon(appid: str, steam_roots: list[Path]) -> str:
    image_suffixes = {".ico", ".png", ".jpg", ".jpeg", ".bmp", ".webp"}
    hash_pattern = re.compile(r"^[0-9a-fA-F]{40}$")
    legacy_names = [
        f"{appid}_icon.ico",
        f"{appid}_icon.png",
        f"{appid}_icon.jpg",
        f"{appid}_header.jpg",
        f"{appid}_library_600x900.jpg",
        f"{appid}_capsule_184x69.jpg",
    ]
    app_cache_fallback_names = [
        "icon.ico",
        "logo.png",
        "logo.jpg",
        "header.jpg",
        "library_600x900.jpg",
        "capsule_184x69.jpg",
        "library_hero.jpg",
    ]

    for root in steam_roots:
        cache = root / "appcache" / "librarycache"
        app_cache = cache / appid
        steam_games = root / "steam" / "games"

        if app_cache.exists() and app_cache.is_dir():
            hash_stems: list[str] = []
            for candidate in app_cache.iterdir():
                if not candidate.is_file():
                    continue
                stem = candidate.stem if candidate.suffix else candidate.name
                if hash_pattern.match(stem) and stem not in hash_stems:
                    hash_stems.append(stem)

            for stem in hash_stems:
                candidate = steam_games / f"{stem}.ico"
                if candidate.exists():
                    return str(candidate)

        for name in legacy_names:
            candidate = cache / name
            if candidate.exists():
                return str(candidate)

        if cache.exists():
            for candidate in cache.glob(f"{appid}*"):
                if candidate.is_file() and candidate.suffix.lower() in image_suffixes:
                    return str(candidate)

        if app_cache.exists() and app_cache.is_dir():
            for name in app_cache_fallback_names:
                candidate = app_cache / name
                if candidate.exists():
                    return str(candidate)

            for candidate in sorted(app_cache.iterdir(), key=lambda path: path.name.lower()):
                if candidate.is_file() and candidate.suffix.lower() in image_suffixes:
                    return str(candidate)
    return ""


def installed_steam_games(cancel_requested: Callable[[], bool] | None = None) -> list[dict[str, str]]:
    steam_roots = candidate_steam_roots()
    games: list[dict[str, str]] = []
    seen_appids: set[str] = set()
    should_cancel = cancel_requested or (lambda: False)

    for steam_root in steam_roots:
        if should_cancel():
            return []
        for library in steam_library_paths(steam_root):
            if should_cancel():
                return []
            steamapps = library / "steamapps"
            for manifest in steamapps.glob("appmanifest_*.acf"):
                if should_cancel():
                    return []
                try:
                    data = parse_vdf(manifest.read_text(encoding="utf-8", errors="ignore"))
                except Exception:
                    continue

                app_state = data.get("AppState", data)
                if not isinstance(app_state, dict):
                    continue

                appid = str(app_state.get("appid", "")).strip()
                name = str(app_state.get("name", "")).strip()
                install_dir = str(app_state.get("installdir", "")).strip()
                if not appid or not name or appid in seen_appids:
                    continue

                install_path = library / "steamapps" / "common" / install_dir if install_dir else library / "steamapps"
                games.append(
                    {
                        "appid": appid,
                        "name": name,
                        "uri": f"steam://rungameid/{appid}",
                        "install_path": str(install_path) if install_path.exists() else "",
                        "icon_path": find_steam_icon(appid, steam_roots),
                    }
                )
                seen_appids.add(appid)

    return sorted(games, key=lambda game: game["name"].lower())


def is_steam_uri(value: str) -> bool:
    return value.strip().lower().startswith("steam://")


def is_steam_item(item: "LauncherItem") -> bool:
    return is_steam_uri(item.path)


def steam_appid_from_uri(value: str) -> str:
    match = re.fullmatch(r"steam://rungameid/([1-9][0-9]*)", str(value or "").strip(), re.IGNORECASE)
    return match.group(1) if match else ""


def trusted_steam_install_index(
    appids: set[str],
    cancel_requested: Callable[[], bool] | None = None,
) -> dict[str, str]:
    requested = {appid for appid in appids if re.fullmatch(r"[1-9][0-9]*", appid)}
    if not requested:
        return {}
    should_cancel = cancel_requested or (lambda: False)
    libraries: list[Path] = []
    seen_libraries: set[str] = set()
    for steam_root in candidate_steam_roots():
        if should_cancel():
            return {}
        for library in steam_library_paths(steam_root):
            canonical_library = canonical_executable_path(str(library))
            if canonical_library and canonical_library not in seen_libraries:
                seen_libraries.add(canonical_library)
                libraries.append(library)

    resolved: dict[str, str] = {}
    for appid in sorted(requested):
        if should_cancel():
            return {}
        matches: set[str] = set()
        for library in libraries:
            if should_cancel():
                return {}
            manifest = library / "steamapps" / f"appmanifest_{appid}.acf"
            if not manifest.is_file():
                continue
            try:
                data = parse_vdf(manifest.read_text(encoding="utf-8", errors="ignore"))
            except (OSError, ValueError):
                continue
            app_state = data.get("AppState", data)
            if not isinstance(app_state, dict) or str(app_state.get("appid", "")).strip() != appid:
                continue
            install_dir = str(app_state.get("installdir", "")).strip()
            if (
                not install_dir
                or install_dir in {".", ".."}
                or "/" in install_dir
                or "\\" in install_dir
                or ":" in install_dir
                or os.path.isabs(install_dir)
            ):
                continue
            common_directory = library / "steamapps" / "common"
            candidate = common_directory / install_dir
            try:
                if not candidate.is_dir():
                    continue
            except OSError:
                continue
            common_path = canonical_executable_path(str(common_directory))
            candidate_path = canonical_steam_install_directory(str(candidate))
            if (
                not common_path
                or not candidate_path
                or canonical_executable_path(str(Path(candidate_path).parent)) != common_path
            ):
                continue
            matches.add(candidate_path)
        if len(matches) == 1:
            resolved[appid] = next(iter(matches))
    return resolved


def trusted_steam_install_directory(appid: str) -> str:
    return trusted_steam_install_index({appid}).get(appid, "")


def steam_process_running() -> bool:
    if not WINDOWS:
        return False
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq steam.exe", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=creationflags,
            check=False,
        )
        for row in csv.reader(result.stdout.splitlines()):
            if row and row[0].strip().lower() == "steam.exe":
                return True
        return False
    except Exception:
        return False


def steam_login_users(steam_roots: list[Path]) -> list[dict[str, str]]:
    users: list[dict[str, str]] = []
    seen_ids: set[str] = set()

    for root in steam_roots:
        login_file = root / "config" / "loginusers.vdf"
        if not login_file.exists():
            continue
        try:
            data = parse_vdf(login_file.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue

        user_data = data.get("users", data)
        if not isinstance(user_data, dict):
            continue

        for steam_id, value in user_data.items():
            if steam_id in seen_ids or not isinstance(value, dict):
                continue
            users.append(
                {
                    "steam_id": str(steam_id),
                    "account": str(value.get("AccountName", "")),
                    "persona": str(value.get("PersonaName", "")),
                    "most_recent": str(value.get("MostRecent", "0")),
                    "allow_auto_login": str(value.get("AllowAutoLogin", "0")),
                    "remember_password": str(
                        value.get("RememberPassword", value.get("AllowAutoLogin", "0"))
                    ),
                }
            )
            seen_ids.add(steam_id)

    return users


def steam_login_status() -> dict[str, Any]:
    roots = candidate_steam_roots()
    users = steam_login_users(roots)
    recent = next((user for user in users if user["most_recent"] == "1"), None)
    running = steam_process_running()
    remembered_user = next((user for user in users if steam_user_has_remembered_login(user)), None)
    likely_available = bool(running or remembered_user)
    display_user = recent or (users[0] if len(users) == 1 else None)
    return {
        "installed": bool(roots),
        "roots": roots,
        "running": running,
        "users": users,
        "recent_user": display_user,
        "likely_login_available": likely_available,
    }


def steam_user_has_remembered_login(user: dict[str, str]) -> bool:
    return user.get("allow_auto_login") == "1" or user.get("remember_password") == "1"


def steam_login_needs_attention(status: dict[str, Any] | None = None) -> bool:
    if status is not None:
        if not status["installed"]:
            return False
        return not bool(status.get("likely_login_available"))

    roots = candidate_steam_roots()
    if not roots:
        return False
    users = steam_login_users(roots)
    if any(steam_user_has_remembered_login(user) for user in users):
        return False
    return not steam_process_running()


class SteamImportWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def run(self) -> None:
        thread = QThread.currentThread()

        def cancel_requested() -> bool:
            return thread.isInterruptionRequested()

        try:
            games = installed_steam_games(cancel_requested)
            if cancel_requested():
                self.cancelled.emit()
            else:
                self.finished.emit(games)
        except Exception as exc:
            if cancel_requested():
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))


@dataclass(frozen=True)
class ItemProcessState:
    identities: tuple[ProcessIdentity, ...] = ()
    supported: bool = False

    @property
    def running(self) -> bool:
        return bool(self.identities)


@dataclass
class PendingClose:
    identities: tuple[ProcessIdentity, ...]
    deadline: float


@dataclass(frozen=True)
class ProcessScanResult:
    generation: int
    completed_at: float
    snapshot: ProcessSnapshotIndex
    states: dict[str, ItemProcessState]
    fingerprints: dict[str, tuple[str, ...]]


@dataclass
class PendingLaunchCheck:
    generation: int
    fingerprint: tuple[str, ...]
    target_key: str
    future: Future[ProcessScanResult]


def default_allow_multiple_instances(path: str, category: str = "") -> bool:
    value = str(path or "").strip()
    if is_uri(value):
        return not is_steam_uri(value)
    executable_name = Path(value).name.casefold()
    category_name = str(category or "").strip().casefold()
    return executable_name in BROWSER_EXECUTABLE_NAMES or category_name in {
        "browser",
        "browsers",
        "web",
        "브라우저",
        "인터넷",
    }


@dataclass
class LauncherItem:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    path: str = ""
    shortcut_path: str = ""
    arguments: str = ""
    working_dir: str = ""
    icon_path: str = ""
    category: str = "General"
    favorite: bool = False
    allow_multiple_instances: bool = False
    added_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LauncherItem":
        item = cls()
        for key in (
            "id",
            "name",
            "path",
            "shortcut_path",
            "arguments",
            "working_dir",
            "icon_path",
            "category",
            "added_at",
        ):
            value = data.get(key)
            if isinstance(value, str):
                setattr(item, key, value)

        favorite = data.get("favorite", item.favorite)
        if isinstance(favorite, bool):
            item.favorite = favorite
        elif isinstance(favorite, (int, float)):
            item.favorite = favorite != 0
        elif isinstance(favorite, str):
            item.favorite = favorite.strip().lower() in {"1", "true", "yes", "on"}

        if "allow_multiple_instances" in data:
            allow_multiple = data.get("allow_multiple_instances")
            if isinstance(allow_multiple, bool):
                item.allow_multiple_instances = allow_multiple
            elif isinstance(allow_multiple, (int, float)):
                item.allow_multiple_instances = allow_multiple != 0
            elif isinstance(allow_multiple, str):
                item.allow_multiple_instances = allow_multiple.strip().lower() in {"1", "true", "yes", "on"}
        else:
            item.allow_multiple_instances = default_allow_multiple_instances(item.path, item.category)

        item.id = item.id.strip() or str(uuid.uuid4())
        item.name = item.name.strip()
        item.category = item.category.strip() or "General"
        item.name = item.name or Path(item.path).stem or "Untitled"
        return item


def item_process_fingerprint(item: LauncherItem) -> tuple[str, ...]:
    return (
        item.path.strip(),
        item.shortcut_path.strip(),
        item.arguments.strip(),
        item.working_dir.strip(),
    )


def item_launch_target_key(item: LauncherItem) -> str:
    appid = steam_appid_from_uri(item.path)
    if appid:
        return f"steam:{appid}"
    raw_path = os.path.expandvars(os.path.expanduser(item.path.strip().strip('"')))
    executable = os.path.normcase(os.path.normpath(os.path.abspath(raw_path))).casefold() if raw_path else ""
    arguments = "\0".join(item_process_fingerprint(item)[1:3])
    return f"exe:{executable}\0{arguments}" if executable else f"path:{item.path.strip().casefold()}"


def item_process_state(
    item: LauncherItem,
    snapshot: tuple[ProcessIdentity, ...] | ProcessSnapshotIndex,
    trusted_steam_installs: dict[str, str] | None = None,
) -> ItemProcessState:
    if isinstance(snapshot, ProcessSnapshotIndex) and not snapshot.session_verified:
        return ItemProcessState()
    path = item.path.strip()
    if is_steam_item(item):
        appid = steam_appid_from_uri(path)
        if not appid:
            return ItemProcessState()
        install_directory = (
            trusted_steam_installs.get(appid, "")
            if trusted_steam_installs is not None
            else trusted_steam_install_directory(appid)
        )
        if not install_directory:
            return ItemProcessState()
        roots = match_steam_install_directory(snapshot, install_directory)
        return ItemProcessState(
            identities=roots + process_descendants(snapshot, roots),
            supported=True,
        )
    if is_uri(path):
        return ItemProcessState()
    if Path(path).suffix.casefold() != ".exe":
        return ItemProcessState()
    executable = canonical_executable_path(path)
    if not executable:
        return ItemProcessState()
    roots = match_executable(snapshot, executable)
    if item.arguments.strip():
        roots = tuple(
            identity
            for identity in roots
            if command_line_matches_arguments(identity, item.arguments)
        )
    identities = roots + process_descendants(snapshot, roots)
    return ItemProcessState(
        identities=identities,
        supported=True,
    )


def build_process_scan_result(
    generation: int,
    items: tuple[LauncherItem, ...],
    cancel_requested: Callable[[], bool],
) -> ProcessScanResult:
    snapshot = snapshot_process_index(cancel_requested)
    if not snapshot.session_verified:
        raise RuntimeError("The current Windows session could not be verified.")
    if cancel_requested():
        raise RuntimeError("Process scan cancelled.")
    steam_appids = {
        appid
        for item in items
        if (appid := steam_appid_from_uri(item.path))
    }
    trusted_installs = trusted_steam_install_index(steam_appids, cancel_requested)
    states = {
        item.id: item_process_state(item, snapshot, trusted_installs)
        for item in items
    }
    fingerprints = {item.id: item_process_fingerprint(item) for item in items}
    return ProcessScanResult(
        generation=generation,
        completed_at=time.monotonic(),
        snapshot=snapshot,
        states=states,
        fingerprints=fingerprints,
    )


def submit_daemon_future(
    function: Callable[..., ProcessScanResult],
    *args: Any,
) -> Future[ProcessScanResult]:
    future: Future[ProcessScanResult] = Future()

    def run() -> None:
        if not future.set_running_or_notify_cancel():
            return
        try:
            result = function(*args)
        except BaseException as exc:
            if not future.cancelled():
                future.set_exception(exc)
        else:
            if not future.cancelled():
                future.set_result(result)

    Thread(target=run, name="pccafe-process-scan", daemon=True).start()
    return future


class LauncherStore:
    def __init__(self, data_path: Path) -> None:
        self.data_path = data_path
        self.items: list[LauncherItem] = []
        self._items_by_id: dict[str, LauncherItem] = {}
        self._persisted_items_data: list[dict[str, Any]] = []
        self._unsupported_schema_version: int | None = None

    def rebuild_index(self) -> None:
        self._items_by_id = {item.id: item for item in self.items}

    def remember_persisted_state(self) -> None:
        self._persisted_items_data = [asdict(item) for item in self.items]

    def restore_persisted_state(self) -> None:
        self.items = [LauncherItem.from_dict(dict(item)) for item in self._persisted_items_data]
        self.rebuild_index()

    def _items_data_from_json(self, data: Any) -> list[Any]:
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            version = schema_version_value(data, APP_LIST_SCHEMA_VERSION)
            if version > APP_LIST_SCHEMA_VERSION:
                raise UnsupportedAppListSchemaError(version)
            items = data.get("items", [])
            if not isinstance(items, list):
                raise ValueError("App list 'items' must be a list.")
            return items
        raise ValueError("App list JSON must be a list or an object.")

    def load(self) -> None:
        self._unsupported_schema_version = None
        if not self.data_path.exists():
            self.items = []
            self.rebuild_index()
            self.remember_persisted_state()
            return

        try:
            raw = self.data_path.read_text(encoding="utf-8")
            data = json.loads(raw) if raw.strip() else []
            items_data = self._items_data_from_json(data)
            self.items = []
            seen_ids: set[str] = set()
            for item_data in items_data:
                if not isinstance(item_data, dict):
                    continue
                item = LauncherItem.from_dict(item_data)
                if item.id in seen_ids:
                    item.id = str(uuid.uuid4())
                seen_ids.add(item.id)
                self.items.append(item)
            self.rebuild_index()
            self.remember_persisted_state()
        except UnsupportedAppListSchemaError as exc:
            self._unsupported_schema_version = exc.version
            QMessageBox.warning(
                None,
                tr_text("schema_blocked_title"),
                tr_text(
                    "schema_blocked_message",
                    version=exc.version,
                    supported=APP_LIST_SCHEMA_VERSION,
                ),
            )
            self.items = []
            self.rebuild_index()
            self.remember_persisted_state()
        except Exception as exc:
            try:
                backup_path = self.data_path.with_name(f"{self.data_path.name}.bak")
                shutil.copy2(self.data_path, backup_path)
            except Exception:
                pass
            QMessageBox.warning(
                None,
                tr_text("load_error_title"),
                tr_text("load_error_message", error=exc),
            )
            self.items = []
            self.rebuild_index()
            self.remember_persisted_state()

    def save(self) -> bool:
        if self._unsupported_schema_version is not None:
            QMessageBox.warning(
                None,
                tr_text("schema_save_blocked_title"),
                tr_text(
                    "schema_save_blocked_message",
                    version=self._unsupported_schema_version,
                    supported=APP_LIST_SCHEMA_VERSION,
                ),
            )
            self.restore_persisted_state()
            return False
        self.rebuild_index()
        data = {
            SCHEMA_VERSION_KEY: APP_LIST_SCHEMA_VERSION,
            "items": [asdict(item) for item in self.items],
        }
        try:
            atomic_write_json(self.data_path, data, uuid.uuid4().hex)
        except Exception as exc:
            self.restore_persisted_state()
            QMessageBox.warning(
                None,
                tr_text("save_error_title"),
                tr_text("save_error_message", error=exc),
            )
            return False
        self.remember_persisted_state()
        return True

    def get(self, item_id: str | None) -> LauncherItem | None:
        if not item_id:
            return None
        if len(self._items_by_id) != len(self.items) or item_id not in self._items_by_id:
            self.rebuild_index()
        return self._items_by_id.get(item_id)

    def remove(self, item_id: str) -> None:
        self.items = [item for item in self.items if item.id != item_id]
        self.rebuild_index()

    def categories(self) -> list[str]:
        values = sorted({item.category.strip() for item in self.items if item.category.strip()})
        return values or ["General"]


def is_uri(value: str) -> bool:
    value = value.strip()
    if re.match(r"^[a-zA-Z]:[\\/]", value):
        return False
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", value))


def normalize_icon_location(value: str) -> str:
    value = value.strip()
    if not value:
        return ""

    if value.startswith('"'):
        end_quote = value.find('"', 1)
        if end_quote > 1:
            quoted = value[1:end_quote]
            if Path(quoted).exists():
                return quoted

    if Path(value).exists():
        return value

    if "," in value:
        candidate = value.rsplit(",", 1)[0].strip().strip('"')
        if Path(candidate).exists():
            return candidate

    return ""


def shortcut_infos(paths: list[str]) -> dict[str, dict[str, str]]:
    shortcut_paths = [str(Path(path)) for path in paths if WINDOWS and path.lower().endswith(".lnk")]
    if not shortcut_paths:
        return {}
    command = (
        "$paths=@(ConvertFrom-Json $env:SHORTCUT_PATHS_JSON);"
        "$shell=New-Object -ComObject WScript.Shell;"
        "$items=@(foreach($path in $paths){"
        "try{$s=$shell.CreateShortcut([string]$path);"
        "[pscustomobject]@{InputPath=[string]$path;TargetPath=$s.TargetPath;Arguments=$s.Arguments;"
        "WorkingDirectory=$s.WorkingDirectory;IconLocation=$s.IconLocation}}"
        "catch{[pscustomobject]@{InputPath=[string]$path;TargetPath='';Arguments='';"
        "WorkingDirectory='';IconLocation=''}}});"
        "ConvertTo-Json -InputObject $items -Compress"
    )
    env = os.environ.copy()
    env["SHORTCUT_PATHS_JSON"] = json.dumps(shortcut_paths, ensure_ascii=False)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
            capture_output=True,
            text=True,
            timeout=max(3, min(30, len(shortcut_paths) * 2)),
            env=env,
            creationflags=creationflags,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            parsed = json.loads(result.stdout)
            rows = parsed if isinstance(parsed, list) else [parsed]
            infos: dict[str, dict[str, str]] = {}
            for row in rows:
                if not isinstance(row, dict):
                    continue
                input_path = str(row.get("InputPath") or "")
                if not input_path:
                    continue
                infos[input_path.casefold()] = {
                    key: str(row.get(key) or "")
                    for key in ("TargetPath", "Arguments", "WorkingDirectory", "IconLocation")
                }
            return infos
    except Exception:
        return {}

    return {}


def shortcut_info(path: str) -> dict[str, str]:
    if not WINDOWS or not path.lower().endswith(".lnk"):
        return {}
    return shortcut_infos([path]).get(str(Path(path)).casefold(), {})


def item_from_path(path: str, shortcut_data: dict[str, str] | None = None) -> LauncherItem:
    file_path = Path(path)
    extension = file_path.suffix.lower()
    item = LauncherItem(
        name=file_path.stem or file_path.name,
        path=str(file_path),
        shortcut_path=str(file_path) if extension == ".lnk" else "",
        working_dir=str(file_path.parent) if file_path.exists() else "",
        icon_path=str(file_path),
        category="General",
    )

    info = shortcut_info(str(file_path)) if shortcut_data is None else shortcut_data
    if info:
        if info.get("TargetPath"):
            item.path = info["TargetPath"]
        if info.get("Arguments"):
            item.arguments = info["Arguments"]
        if info.get("WorkingDirectory"):
            item.working_dir = info["WorkingDirectory"]
        icon_path = normalize_icon_location(info.get("IconLocation", ""))
        if icon_path:
            item.icon_path = icon_path
        elif info.get("TargetPath") and Path(info["TargetPath"]).exists():
            item.icon_path = info["TargetPath"]

    item.allow_multiple_instances = default_allow_multiple_instances(item.path, item.category)
    return item


def shell_execute(path: str, arguments: str = "", working_dir: str = "") -> None:
    if WINDOWS:
        shell32 = ctypes.windll.shell32
        result = shell32.ShellExecuteW(
            None,
            "open",
            path,
            arguments or None,
            working_dir or None,
            1,
        )
        if result <= 32:
            raise OSError(f"ShellExecute failed with code {result}")
        return

    args = [path] + shlex.split(arguments)
    subprocess.Popen(args, cwd=working_dir or None)


def dropped_local_paths(mime_data: Any) -> list[str]:
    if not mime_data.hasUrls():
        return []
    return [url.toLocalFile() for url in mime_data.urls() if url.isLocalFile() and url.toLocalFile()]


class IconOnlyItemDelegate(QStyledItemDelegate):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.steam_badge_pixmap = QPixmap()
        for candidate in STEAM_BADGE_CANDIDATES:
            pixmap = QPixmap(str(candidate))
            if not pixmap.isNull():
                self.steam_badge_pixmap = pixmap
                break

    def favorite_badge_polygon(self, center: QPointF, outer_radius: float, inner_radius: float) -> QPolygonF:
        points = []
        for index in range(10):
            angle = -math.pi / 2 + index * math.pi / 5
            radius = outer_radius if index % 2 == 0 else inner_radius
            points.append(QPointF(center.x() + math.cos(angle) * radius, center.y() + math.sin(angle) * radius))
        return QPolygonF(points)

    def item_content_rect(self, option_rect: QRect) -> QRect:
        return option_rect.adjusted(4, 4, -4, -4)

    def badge_size_for_item_rect(self, item_rect: QRect) -> int:
        return max(14, min(24, item_rect.width() // 4, item_rect.height() // 4))

    def badge_rects_for_item_rect(self, item_rect: QRect, is_steam: bool) -> tuple[QRect, QRect]:
        badge_size = self.badge_size_for_item_rect(item_rect)
        steam_rect = QRect(
            item_rect.right() - badge_size + 1,
            item_rect.top(),
            badge_size,
            badge_size,
        )
        favorite_rect = steam_rect.translated(-(badge_size + 3), 0) if is_steam else steam_rect
        return favorite_rect, steam_rect

    def draw_favorite_badge(self, painter: QPainter, rect: QRect, palette: dict[str, str], active: bool = True) -> None:
        shadow_rect = rect.translated(1, 1)
        shadow = QColor(0, 0, 0, 125 if active else 80)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shadow)
        painter.drawEllipse(shadow_rect)

        badge_fill = qcolor(palette["accent"] if active else palette["button_hover"])
        badge_fill.setAlpha(235 if active else 215)
        badge_border = qcolor(palette["text"] if active else palette["accent"])
        badge_border.setAlpha(210 if active else 235)
        painter.setPen(QPen(badge_border, 1.2))
        painter.setBrush(badge_fill)
        painter.drawEllipse(rect)

        center = QPointF(rect.center())
        outer = rect.width() * 0.34
        star = self.favorite_badge_polygon(center, outer, outer * 0.45)
        painter.setPen(QPen(QColor(0, 0, 0, 90 if active else 55), 0.8))
        star_color = QColor(255, 255, 255, 245)
        star_color.setAlpha(245 if active else 225)
        painter.setBrush(star_color)
        painter.drawPolygon(star)

        if not active:
            bubble_size = max(9, int(rect.width() * 0.46))
            bubble_rect = QRect(
                rect.right() - bubble_size + 2,
                rect.bottom() - bubble_size + 2,
                bubble_size,
                bubble_size,
            )
            bubble_fill = qcolor(palette["text"])
            bubble_fill.setAlpha(245)
            bubble_border = qcolor(palette["accent"])
            bubble_border.setAlpha(245)
            painter.setPen(QPen(bubble_border, 1.1))
            painter.setBrush(bubble_fill)
            painter.drawEllipse(bubble_rect)

            plus_size = max(4.0, bubble_rect.width() * 0.42)
            plus_center = QPointF(bubble_rect.center())
            plus_pen = QPen(qcolor(palette["accent"]), max(1.5, bubble_rect.width() * 0.14))
            plus_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(plus_pen)
            painter.drawLine(
                QPointF(plus_center.x() - plus_size / 2, plus_center.y()),
                QPointF(plus_center.x() + plus_size / 2, plus_center.y()),
            )
            painter.drawLine(
                QPointF(plus_center.x(), plus_center.y() - plus_size / 2),
                QPointF(plus_center.x(), plus_center.y() + plus_size / 2),
            )

    def draw_steam_badge(self, painter: QPainter, rect: QRect, palette: dict[str, str]) -> None:
        if not self.steam_badge_pixmap.isNull():
            painter.drawPixmap(
                rect,
                self.steam_badge_pixmap.scaled(
                    rect.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                ),
            )
            return

        shadow_rect = rect.translated(1, 1)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 135))
        painter.drawEllipse(shadow_rect)

        badge_fill = qcolor("#0b5f8f")
        badge_fill.setAlpha(245)
        painter.setPen(QPen(qcolor(palette["text"]), 1.0))
        painter.setBrush(badge_fill)
        painter.drawEllipse(rect)

        size = max(1, rect.width())
        x = rect.left()
        y = rect.top()
        upper = QPointF(x + size * 0.68, y + size * 0.34)
        lower = QPointF(x + size * 0.33, y + size * 0.66)
        arm_pen = QPen(QColor(255, 255, 255, 245), max(2.0, size * 0.15))
        arm_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arm_pen)
        painter.drawLine(lower, upper)

        painter.setPen(QPen(QColor(255, 255, 255, 245), max(1.2, size * 0.10)))
        painter.setBrush(badge_fill)
        painter.drawEllipse(upper, size * 0.22, size * 0.22)
        painter.drawEllipse(lower, size * 0.16, size * 0.16)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 245))
        painter.drawEllipse(upper, size * 0.09, size * 0.09)

    def draw_running_badge(self, painter: QPainter, item_rect: QRect, palette: dict[str, str]) -> None:
        badge_size = self.badge_size_for_item_rect(item_rect)
        rect = QRect(
            item_rect.right() - badge_size + 1,
            item_rect.bottom() - badge_size + 1,
            badge_size,
            badge_size,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 130))
        painter.drawEllipse(rect.translated(1, 1))
        fill = QColor("#27d17f")
        fill.setAlpha(245)
        border = qcolor(palette["text"])
        border.setAlpha(235)
        painter.setPen(QPen(border, 1.2))
        painter.setBrush(fill)
        painter.drawEllipse(rect)
        dot_size = max(4, int(badge_size * 0.32))
        dot_rect = QRect(0, 0, dot_size, dot_size)
        dot_rect.moveCenter(rect.center())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 245))
        painter.drawEllipse(dot_rect)

    def paint(self, painter: QPainter, option, index) -> None:  # noqa: ANN001
        widget = option.widget
        window = widget.window() if widget is not None else None
        skin = getattr(window, "skin", SkinSettings())
        palette = skin.palette()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        item_rect = self.item_content_rect(option.rect)
        is_add_action = bool(index.data(ADD_ACTION_ROLE))

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if selected or hovered:
            fill = qcolor(palette["selection"] if selected else palette["button_hover"])
            fill.setAlpha(215 if selected else 90)
            border = qcolor(palette["selection_border"] if selected else palette["accent"])
            border.setAlpha(235 if selected else 120)
            painter.setPen(QPen(border, 2 if selected else 1))
            painter.setBrush(fill)
            painter.drawRoundedRect(item_rect.adjusted(1, 1, -1, -1) if selected else item_rect, 9, 9)

        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if isinstance(icon, QIcon) and not icon.isNull():
            base_size = widget.iconSize() if widget is not None else QSize(DEFAULT_ICON_SIZE, DEFAULT_ICON_SIZE)
            boost = 0
            if selected or hovered:
                boost = max(2, min(8, base_size.width() // 14))
            max_width = max(1, item_rect.width() - 12)
            max_height = max(1, item_rect.height() - 12)
            icon_width = min(max_width, base_size.width() + boost)
            icon_height = min(max_height, base_size.height() + boost)
            icon_rect = QRect(
                item_rect.center().x() - icon_width // 2,
                item_rect.center().y() - icon_height // 2,
                icon_width,
                icon_height,
            )
            launch_blocked = bool(index.data(LAUNCH_BLOCKED_ROLE))
            mode = (
                QIcon.Mode.Normal
                if option.state & QStyle.StateFlag.State_Enabled and not launch_blocked
                else QIcon.Mode.Disabled
            )
            state = QIcon.State.On if selected else QIcon.State.Off
            icon.paint(painter, icon_rect, Qt.AlignmentFlag.AlignCenter, mode, state)

        is_favorite = bool(index.data(FAVORITE_ROLE))
        is_steam = bool(index.data(STEAM_ROLE))
        show_favorite_hint = hovered and not selected and not is_favorite and not is_add_action
        if is_favorite or is_steam or show_favorite_hint:
            favorite_rect, steam_rect = self.badge_rects_for_item_rect(item_rect, is_steam)
            if is_steam:
                self.draw_steam_badge(painter, steam_rect, palette)
            if is_favorite:
                self.draw_favorite_badge(painter, favorite_rect, palette)
            elif show_favorite_hint:
                self.draw_favorite_badge(painter, favorite_rect.adjusted(-2, -2, 2, 2), palette, active=False)

        if bool(index.data(RUNNING_ROLE)):
            self.draw_running_badge(painter, item_rect, palette)

        painter.restore()

    def sizeHint(self, option, index) -> QSize:  # noqa: ANN001
        widget = option.widget
        if widget is not None:
            return widget.gridSize()
        return super().sizeHint(option, index)


class AppListWidget(QListWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.drag_highlight_active = False
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragEnabled(False)
        self.setDropIndicatorShown(False)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setItemDelegate(IconOnlyItemDelegate(self))

    def set_drag_highlight_active(self, active: bool) -> None:
        active = bool(active)
        if self.drag_highlight_active == active:
            return
        self.drag_highlight_active = active
        self.viewport().update()

    def is_add_action_item(self, item: QListWidgetItem | None) -> bool:
        return bool(item is not None and item.data(ADD_ACTION_ROLE))

    def icon_only_active(self) -> bool:
        return bool(getattr(self.window(), "icon_only", False))

    def trigger_add_action(self) -> None:
        if self.icon_only_active():
            return
        window = self.window()
        if hasattr(window, "add_files_dialog"):
            window.add_files_dialog()

    def favorite_badge_rect_for_item(self, item: QListWidgetItem | None) -> QRect:
        if item is None or self.is_add_action_item(item):
            return QRect()

        item_rect = self.visualItemRect(item)
        if item_rect.isNull() or item_rect.width() <= 0 or item_rect.height() <= 0:
            return QRect()

        delegate = self.itemDelegate()
        is_steam = bool(item.data(STEAM_ROLE))
        if isinstance(delegate, IconOnlyItemDelegate):
            content_rect = delegate.item_content_rect(item_rect)
            favorite_rect, _ = delegate.badge_rects_for_item_rect(content_rect, is_steam)
        else:
            content_rect = item_rect.adjusted(4, 4, -4, -4)
            badge_size = max(14, min(24, content_rect.width() // 4, content_rect.height() // 4))
            favorite_rect = QRect(
                content_rect.right() - badge_size + 1,
                content_rect.top(),
                badge_size,
                badge_size,
            )
            if is_steam:
                favorite_rect.translate(-(badge_size + 3), 0)

        return favorite_rect.adjusted(-7, -7, 7, 7)

    def favorite_badge_item_at(self, point: QPoint) -> QListWidgetItem | None:
        if self.icon_only_active():
            return None
        item = self.itemAt(point)
        if item is None:
            return None
        return item if self.favorite_badge_rect_for_item(item).contains(point) else None

    def paintEvent(self, event) -> None:  # noqa: ANN001
        super().paintEvent(event)
        if not self.drag_highlight_active:
            return

        window = self.window()
        skin = getattr(window, "skin", SkinSettings())
        palette = skin.palette()
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        panel_rect = self.viewport().rect().adjusted(6, 6, -6, -6)
        if self.drag_highlight_active:
            fill = qcolor(palette["selection"])
            fill.setAlpha(55)
            border = qcolor(palette["accent"])
            border.setAlpha(230)
            painter.setPen(QPen(border, 2))
            painter.setBrush(fill)
            painter.drawRoundedRect(panel_rect, 8, 8)

        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        if event.button() == Qt.MouseButton.LeftButton:
            item = self.itemAt(event.position().toPoint())
            favorite_item = self.favorite_badge_item_at(event.position().toPoint())
            if favorite_item is not None:
                self.setCurrentItem(favorite_item)
                window = self.window()
                if hasattr(window, "toggle_item_favorite"):
                    window.toggle_item_favorite(favorite_item.data(Qt.ItemDataRole.UserRole))
                event.accept()
                return
            if self.is_add_action_item(item):
                self.trigger_add_action()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: ANN001
        if event.button() == Qt.MouseButton.LeftButton and self.favorite_badge_item_at(event.position().toPoint()) is not None:
            event.accept()
            return
        if self.is_add_action_item(self.itemAt(event.position().toPoint())):
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001
        if self.favorite_badge_item_at(event.position().toPoint()) is not None:
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001
        self.viewport().unsetCursor()
        super().leaveEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: ANN001
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}:
            if self.icon_only_active():
                current = self.currentItem()
                if current is not None and not self.is_add_action_item(current):
                    window = self.window()
                    if hasattr(window, "launch_selected"):
                        window.launch_selected()
                        event.accept()
                        return
            if self.is_add_action_item(self.currentItem()):
                self.trigger_add_action()
                event.accept()
                return
        super().keyPressEvent(event)

    def dragEnterEvent(self, event) -> None:  # noqa: ANN001
        if self.icon_only_active():
            event.ignore()
            return
        if dropped_local_paths(event.mimeData()):
            self.set_drag_highlight_active(True)
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:  # noqa: ANN001
        if self.icon_only_active():
            event.ignore()
            return
        if dropped_local_paths(event.mimeData()):
            self.set_drag_highlight_active(True)
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event) -> None:  # noqa: ANN001
        self.set_drag_highlight_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:  # noqa: ANN001
        if self.icon_only_active():
            self.set_drag_highlight_active(False)
            event.ignore()
            return
        self.set_drag_highlight_active(False)
        window = self.window()
        paths = dropped_local_paths(event.mimeData())
        if paths and hasattr(window, "add_paths"):
            window.add_paths(paths)
            event.acceptProposedAction()
            return
        super().dropEvent(event)


class BackgroundWidget(QWidget):
    def __init__(self, skin: SkinSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.skin = skin
        self.background_pixmap = QPixmap()
        self.cached_background_pixmap = QPixmap()
        self.cached_background_key: tuple[int, int, int, int, int, int, str, str, str] | None = None
        self.asset_pixmaps: dict[str, QPixmap] = {}
        self.content_top_offset = 0
        self.setAutoFillBackground(False)
        self.set_skin(skin)

    def set_content_top_offset(self, offset: int) -> None:
        self.content_top_offset = max(0, offset)
        self.update()

    def invalidate_background_cache(self) -> None:
        self.cached_background_pixmap = QPixmap()
        self.cached_background_key = None

    def set_skin(self, skin: SkinSettings) -> None:
        self.skin = skin
        background_path = background_image_path(skin.background_image)
        if background_path is not None and background_path.exists():
            self.background_pixmap = QPixmap(str(background_path))
        else:
            self.background_pixmap = QPixmap()
        self.invalidate_background_cache()
        self.asset_pixmaps = {}
        for key in ("main_frame", "detail_frame"):
            asset_path = skin_asset_path(skin_asset_patch(skin).get(key, ""))
            if asset_path is not None:
                pixmap = QPixmap(str(asset_path))
                if not pixmap.isNull():
                    self.asset_pixmaps[key] = pixmap
        self.update()

    def draw_nine_patch(self, painter: QPainter, pixmap: QPixmap, rect: QRect, margin: int) -> None:
        if pixmap.isNull() or rect.width() <= 0 or rect.height() <= 0:
            return

        margin = max(0, min(margin, pixmap.width() // 2, pixmap.height() // 2, rect.width() // 2, rect.height() // 2))
        if margin <= 0:
            painter.drawPixmap(rect, pixmap)
            return

        sw = pixmap.width()
        sh = pixmap.height()
        sx = [0, margin, sw - margin, sw]
        sy = [0, margin, sh - margin, sh]
        dx = [rect.left(), rect.left() + margin, rect.right() + 1 - margin, rect.right() + 1]
        dy = [rect.top(), rect.top() + margin, rect.bottom() + 1 - margin, rect.bottom() + 1]

        for row in range(3):
            for col in range(3):
                source = QRect(sx[col], sy[row], sx[col + 1] - sx[col], sy[row + 1] - sy[row])
                target = QRect(dx[col], dy[row], dx[col + 1] - dx[col], dy[row + 1] - dy[row])
                if source.width() > 0 and source.height() > 0 and target.width() > 0 and target.height() > 0:
                    painter.drawPixmap(target, pixmap, source)

    def background_reference_size(self, ui: dict[str, Any]) -> QSize:
        mode = str(ui.get("background_crop_mode", "advanced")).strip().lower()
        if mode in {"current", "fit_current", "window"}:
            return self.size()

        advanced_width = int_patch_value(ui, "advanced_window_width", DEFAULT_ADVANCED_WINDOW_WIDTH, 800, 2400)
        reference_height = int_patch_value(ui, "window_height", DEFAULT_WINDOW_HEIGHT, 400, 1600)
        return QSize(max(self.width(), advanced_width), max(self.height(), reference_height))

    def background_for_current_size(self, ui: dict[str, Any]) -> QPixmap:
        if self.background_pixmap.isNull() or self.width() <= 0 or self.height() <= 0:
            return QPixmap()

        horizontal_anchor = str(ui.get("background_anchor", "center")).strip().lower()
        vertical_anchor = str(ui.get("background_vertical_anchor", "center")).strip().lower()
        crop_mode = str(ui.get("background_crop_mode", "advanced")).strip().lower()
        reference_size = self.background_reference_size(ui)
        cache_key = (
            int(self.background_pixmap.cacheKey()),
            self.width(),
            self.height(),
            reference_size.width(),
            reference_size.height(),
            int(bool(self.skin.detail_panel_visible)),
            horizontal_anchor,
            vertical_anchor,
            crop_mode,
        )
        if self.cached_background_key == cache_key and not self.cached_background_pixmap.isNull():
            return self.cached_background_pixmap

        scaled = self.background_pixmap.scaled(
            reference_size,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        if horizontal_anchor == "left":
            x = 0
        elif horizontal_anchor == "right":
            x = max(0, scaled.width() - reference_size.width())
        else:
            x = max(0, (scaled.width() - reference_size.width()) // 2)
        if vertical_anchor == "top":
            y = 0
        elif vertical_anchor == "bottom":
            y = max(0, scaled.height() - reference_size.height())
        else:
            y = max(0, (scaled.height() - reference_size.height()) // 2)

        reference_pixmap = scaled.copy(x, y, reference_size.width(), reference_size.height())
        self.cached_background_pixmap = reference_pixmap.copy(0, 0, self.width(), self.height())
        self.cached_background_key = cache_key
        return self.cached_background_pixmap

    def paintEvent(self, event) -> None:  # noqa: ANN001
        del event
        painter = QPainter(self)
        palette = self.skin.palette()
        ui = skin_ui_patch(self.skin)
        painter.fillRect(self.rect(), qcolor(palette["base"]))

        if not self.background_pixmap.isNull():
            painter.drawPixmap(0, 0, self.background_for_current_size(ui))

            overlay = QColor(0, 0, 0)
            overlay.setAlpha(int(255 * (self.skin.overlay / 100)))
            painter.fillRect(self.rect(), overlay)

        root_margin = int_patch_value(ui, "root_margin", 16, 0, 64)
        panel_spacing = int_patch_value(ui, "panel_spacing", 14, 0, 48)
        detail_width = int_patch_value(ui, "detail_panel_width", 370, 280, 520)
        frame_slice = int_patch_value(ui, "frame_slice", 28, 0, 96)
        detail_frame_slice = int_patch_value(ui, "detail_frame_slice", 28, 0, 96)

        top_offset = self.content_top_offset
        content_height = max(0, self.height() - top_offset - root_margin * 2)
        detail_visible = bool(self.skin.detail_panel_visible)
        detail_frame = self.asset_pixmaps.get("detail_frame")
        main_frame = self.asset_pixmaps.get("main_frame")

        if detail_visible:
            detail_rect = QRect(
                max(root_margin, self.width() - root_margin - detail_width),
                top_offset + root_margin,
                detail_width,
                content_height,
            )
            main_width = max(0, self.width() - root_margin * 2 - panel_spacing - detail_width)
            if detail_frame is not None:
                self.draw_nine_patch(painter, detail_frame, detail_rect, detail_frame_slice)
        else:
            main_width = max(0, self.width() - root_margin * 2)

        main_rect = QRect(root_margin, top_offset + root_margin, main_width, content_height)
        if main_frame is not None:
            self.draw_nine_patch(painter, main_frame, main_rect, frame_slice)

        painter.end()


class WindowTitleBar(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._drag_offset: QPoint | None = None

    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            self._drag_offset = event.globalPosition().toPoint() - window.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            window = self.window()
            if not window.isMaximized() and not window.isFullScreen():
                window.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class UriDialog(QDialog):
    def __init__(self, categories: list[str], language: str = DEFAULT_LANGUAGE, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.language = language if language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE
        self.setWindowTitle(self.t("add_uri_title"))
        self.setMinimumWidth(420)

        self.name_edit = QLineEdit()
        self.uri_edit = QLineEdit()
        self.uri_edit.setPlaceholderText(self.t("uri_placeholder"))
        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        self.category_combo.addItems(categories)

        form = QFormLayout()
        form.addRow(self.t("name"), self.name_edit)
        form.addRow("URI", self.uri_edit)
        form.addRow(self.t("category"), self.category_combo)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        set_dialog_button_texts(self.buttons, self.language)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.buttons)

    def t(self, key: str, **values: Any) -> str:
        return tr_text(key, self.language, **values)

    def accept(self) -> None:
        if not self.name_edit.text().strip() or not self.uri_edit.text().strip():
            QMessageBox.information(self, self.t("missing_value_title"), self.t("missing_uri_message"))
            return
        if not is_uri(self.uri_edit.text()):
            QMessageBox.information(self, self.t("invalid_uri_title"), self.t("invalid_uri_message"))
            return
        super().accept()

    def to_item(self) -> LauncherItem:
        item = LauncherItem(
            name=self.name_edit.text().strip(),
            path=self.uri_edit.text().strip(),
            category=self.category_combo.currentText().strip() or "General",
        )
        item.allow_multiple_instances = default_allow_multiple_instances(item.path, item.category)
        return item


class SkinPreviewWidget(QWidget):
    def __init__(self, settings: SkinSettings, language: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.language = language
        self.background_pixmap = QPixmap()
        self.background_key: tuple[str, int, int] | None = None
        self.scaled_background_pixmap = QPixmap()
        self.scaled_background_key: tuple[int, int, int] | None = None
        self.setMinimumSize(250, 270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.set_settings(settings, language)

    def set_settings(self, settings: SkinSettings, language: str | None = None) -> None:
        self.settings = settings
        if language is not None:
            self.language = language
        background_path = background_image_path(settings.background_image)
        background_key: tuple[str, int, int] | None = None
        if background_path is not None:
            try:
                resolved = background_path.resolve()
                stat = resolved.stat()
                background_key = (str(resolved).casefold(), stat.st_mtime_ns, stat.st_size)
            except OSError:
                background_key = None
        if background_key != self.background_key:
            self.background_key = background_key
            self.scaled_background_pixmap = QPixmap()
            self.scaled_background_key = None
            self.background_pixmap = QPixmap(str(background_path)) if background_key is not None else QPixmap()
        elif background_key is None:
            self.background_pixmap = QPixmap()
        self.update()

    def t(self, key: str, **values: Any) -> str:
        return tr_text(key, self.language, **values)

    def paintEvent(self, event) -> None:  # noqa: ANN001
        del event
        palette = self.settings.palette()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        root = self.rect().adjusted(10, 10, -10, -10)
        border_alpha = int(255 * (max(0, min(100, self.settings.border_opacity)) / 100))
        border_color = qcolor(palette["border"])
        border_color.setAlpha(border_alpha)
        painter.setPen(QPen(border_color, 1))
        painter.setBrush(qcolor(palette["base"]))
        painter.drawRoundedRect(root, 10, 10)

        if not self.background_pixmap.isNull():
            target = root.adjusted(1, 1, -1, -1)
            scaled_key = (int(self.background_pixmap.cacheKey()), target.width(), target.height())
            if self.scaled_background_key != scaled_key or self.scaled_background_pixmap.isNull():
                self.scaled_background_pixmap = self.background_pixmap.scaled(
                    target.size(),
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.scaled_background_key = scaled_key
            scaled = self.scaled_background_pixmap
            source = QRect(
                max(0, (scaled.width() - target.width()) // 2),
                max(0, (scaled.height() - target.height()) // 2),
                target.width(),
                target.height(),
            )
            painter.drawPixmap(target, scaled, source)
            overlay = QColor(0, 0, 0)
            overlay.setAlpha(int(255 * (self.settings.overlay / 100)))
            painter.fillRect(target, overlay)

        title_rect = QRect(root.left() + 14, root.top() + 12, root.width() - 28, 22)
        painter.setPen(qcolor(palette["text"]))
        painter.setFont(QFont("Malgun Gothic", 10, QFont.Weight.Bold))
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.t("skin_preview_section"))

        content = root.adjusted(14, 44, -14, -14)
        list_rect = QRect(content.left(), content.top(), content.width(), int(content.height() * 0.48))
        detail_rect = QRect(content.left(), list_rect.bottom() + 12, content.width(), content.bottom() - list_rect.bottom() - 12)

        panel_alpha = int(255 * (max(0, min(100, self.settings.panel_opacity)) / 100))
        panel_fill = qcolor(palette["panel"])
        panel_fill.setAlpha(max(45, panel_alpha))
        painter.setPen(QPen(border_color, 1))
        painter.setBrush(panel_fill)
        painter.drawRoundedRect(list_rect, 8, 8)
        painter.drawRoundedRect(detail_rect, 8, 8)

        painter.setPen(qcolor(palette["muted"]))
        painter.setFont(QFont("Malgun Gothic", 8, QFont.Weight.Bold))
        painter.drawText(list_rect.adjusted(10, 8, -10, -8), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, self.t("skin_preview_list"))

        icon_y = list_rect.top() + 42
        for index, letter in enumerate(["A", "S", "+"]):
            icon_rect = QRect(list_rect.left() + 18 + index * 54, icon_y, 38, 38)
            fill = qcolor(palette["selection"] if index == 0 else palette["button"])
            icon_border = qcolor(palette["accent"] if index == 0 else palette["border"])
            icon_border.setAlpha(border_alpha)
            painter.setPen(QPen(icon_border, 1))
            painter.setBrush(fill)
            painter.drawRoundedRect(icon_rect, 7, 7)
            painter.setPen(qcolor(palette["text"]))
            painter.setFont(QFont("Malgun Gothic", 12, QFont.Weight.Bold))
            painter.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, letter)

        painter.setPen(qcolor(palette["text"]))
        painter.setFont(QFont("Malgun Gothic", 9, QFont.Weight.Bold))
        painter.drawText(detail_rect.adjusted(12, 10, -12, -10), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, self.t("skin_preview_detail"))

        input_rect = QRect(detail_rect.left() + 12, detail_rect.top() + 42, detail_rect.width() - 24, 28)
        painter.setPen(QPen(border_color, 1))
        painter.setBrush(qcolor(palette["panel_alt"]))
        painter.drawRoundedRect(input_rect, 6, 6)
        painter.setPen(qcolor(palette["muted"]))
        painter.setFont(QFont("Malgun Gothic", 8))
        painter.drawText(input_rect.adjusted(8, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter, "Sample")

        button_rect = QRect(detail_rect.left() + 12, detail_rect.bottom() - 42, 84, 28)
        button_border = qcolor(palette["accent"])
        button_border.setAlpha(border_alpha)
        painter.setPen(QPen(button_border, 1))
        painter.setBrush(qcolor(palette["button"]))
        painter.drawRoundedRect(button_rect, 6, 6)
        painter.setPen(qcolor(palette["text"]))
        painter.setFont(QFont("Malgun Gothic", 8, QFont.Weight.Bold))
        painter.drawText(button_rect, Qt.AlignmentFlag.AlignCenter, self.t("skin_preview_button"))
        painter.end()


class SkinDialog(QDialog):
    def __init__(self, settings: SkinSettings, language: str = DEFAULT_LANGUAGE, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.language = language if language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE
        self.setObjectName("skinDialog")
        self.setWindowTitle(self.t("skin_title"))
        self.setMinimumSize(780, 440)
        self.settings = SkinSettings(
            preset=settings.preset,
            accent=settings.accent,
            font_color=settings.font_color,
            background_image=settings.background_image,
            patch_file=settings.patch_file,
            overlay=settings.overlay,
            panel_opacity=settings.panel_opacity,
            border_opacity=settings.border_opacity,
            language=settings.language,
            detail_panel_visible=settings.detail_panel_visible,
            icon_only=settings.icon_only,
            icon_size=settings.icon_size,
        )
        self.active_patch_file = self.settings.patch_file
        self.skin_profiles = discover_skin_profiles(self.settings.patch_file)

        self.profile_combo = QComboBox()
        self.profile_combo.addItem(self.t("skin_profile_none"), "")
        for profile in self.skin_profiles:
            self.profile_combo.addItem(profile["name"], profile["patch_file"])
        current_profile_index = self.profile_combo.findData(self.settings.patch_file)
        self.profile_combo.setCurrentIndex(current_profile_index if current_profile_index >= 0 else 0)

        self.profile_description = QLabel()
        self.profile_description.setWordWrap(True)
        self.profile_description.setObjectName("skinNotice")

        self.preset_combo = QComboBox()
        self.preset_combo.addItems(SKIN_PRESETS.keys())
        self.preset_combo.setCurrentText(self.settings.preset)

        self.accent_edit = QLineEdit(self.settings.accent)
        self.accent_edit.setReadOnly(True)
        self.accent_button = QPushButton(self.t("choose"))
        self.accent_button.setMinimumWidth(88)

        accent_row = QHBoxLayout()
        accent_row.addWidget(self.accent_edit, 1)
        accent_row.addWidget(self.accent_button)

        self.font_color_edit = QLineEdit(self.settings.font_color)
        self.font_color_edit.setReadOnly(True)
        self.font_color_button = QPushButton(self.t("choose"))
        self.font_color_button.setMinimumWidth(88)
        self.clear_font_color_button = QPushButton(self.t("clear"))

        font_color_row = QHBoxLayout()
        font_color_row.addWidget(self.font_color_edit, 1)
        font_color_row.addWidget(self.font_color_button)
        font_color_row.addWidget(self.clear_font_color_button)

        self.background_edit = QLineEdit(self.settings.background_image)
        self.background_button = QPushButton(self.t("browse"))
        self.clear_background_button = QPushButton(self.t("clear"))

        background_row = QHBoxLayout()
        background_row.addWidget(self.background_edit, 1)
        background_row.addWidget(self.background_button)
        background_row.addWidget(self.clear_background_button)

        self.overlay_slider = QSlider(Qt.Orientation.Horizontal)
        self.overlay_slider.setRange(0, 95)
        self.overlay_slider.setValue(self.settings.overlay)
        self.overlay_label = QLabel()
        self.update_overlay_label()

        overlay_row = QHBoxLayout()
        overlay_row.addWidget(self.overlay_slider, 1)
        overlay_row.addWidget(self.overlay_label)

        self.panel_opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.panel_opacity_slider.setRange(0, 100)
        self.panel_opacity_slider.setValue(self.settings.panel_opacity)
        self.panel_opacity_label = QLabel()
        self.update_panel_opacity_label()

        panel_opacity_row = QHBoxLayout()
        panel_opacity_row.addWidget(self.panel_opacity_slider, 1)
        panel_opacity_row.addWidget(self.panel_opacity_label)

        self.border_opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.border_opacity_slider.setRange(0, 100)
        self.border_opacity_slider.setValue(self.settings.border_opacity)
        self.border_opacity_label = QLabel()
        self.update_border_opacity_label()

        border_opacity_row = QHBoxLayout()
        border_opacity_row.addWidget(self.border_opacity_slider, 1)
        border_opacity_row.addWidget(self.border_opacity_label)

        profile_group = QGroupBox(self.t("skin_profile_section"))
        profile_form = QFormLayout(profile_group)
        profile_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        profile_form.addRow(self.t("skin_profile"), self.profile_combo)
        profile_form.addRow("", self.profile_description)

        basic_group = QGroupBox(self.t("skin_basic_section"))
        basic_form = QFormLayout(basic_group)
        basic_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        basic_form.addRow(self.t("preset"), self.preset_combo)
        basic_form.addRow(self.t("accent"), accent_row)
        basic_form.addRow(self.t("font_color"), font_color_row)

        background_group = QGroupBox(self.t("skin_background_section"))
        background_form = QFormLayout(background_group)
        background_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        background_form.addRow(self.t("background_image"), background_row)
        background_form.addRow(self.t("image_overlay"), overlay_row)
        background_form.addRow(self.t("panel_opacity"), panel_opacity_row)
        background_form.addRow(self.t("border_opacity"), border_opacity_row)

        background_notice = QLabel(self.t("skin_background_notice"))
        background_notice.setWordWrap(True)
        background_notice.setObjectName("skinNotice")
        background_form.addRow("", background_notice)

        self.preview_widget = SkinPreviewWidget(self.current_settings(), self.language)
        preview_group = QGroupBox(self.t("skin_preview_section"))
        preview_layout = QVBoxLayout(preview_group)
        preview_layout.addWidget(self.preview_widget)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        set_dialog_button_texts(self.buttons, self.language)

        layout = QVBoxLayout(self)
        content_layout = QHBoxLayout()
        settings_layout = QVBoxLayout()
        settings_layout.addWidget(profile_group)
        settings_layout.addWidget(basic_group)
        settings_layout.addWidget(background_group)
        settings_layout.addStretch(1)
        content_layout.addLayout(settings_layout, 3)
        content_layout.addWidget(preview_group, 2)
        layout.addLayout(content_layout, 1)
        layout.addWidget(self.buttons)

        self.profile_combo.currentIndexChanged.connect(self.on_profile_changed)
        self.preset_combo.currentTextChanged.connect(self.on_preset_changed)
        self.accent_button.clicked.connect(self.choose_accent)
        self.font_color_button.clicked.connect(self.choose_font_color)
        self.clear_font_color_button.clicked.connect(self.clear_font_color)
        self.background_button.clicked.connect(self.choose_background)
        self.background_edit.textChanged.connect(lambda text: self.update_preview())
        self.clear_background_button.clicked.connect(self.clear_background)
        self.overlay_slider.valueChanged.connect(self.update_overlay_label)
        self.panel_opacity_slider.valueChanged.connect(self.update_panel_opacity_label)
        self.border_opacity_slider.valueChanged.connect(self.update_border_opacity_label)
        self.update_accent_preview()
        self.update_font_color_preview()
        self.update_profile_description()
        self.update_preview()

    def t(self, key: str, **values: Any) -> str:
        return tr_text(key, self.language, **values)

    def current_settings(self) -> SkinSettings:
        return SkinSettings(
            preset=self.preset_combo.currentText(),
            accent=self.accent_edit.text().strip(),
            font_color=self.font_color_edit.text().strip(),
            background_image=self.background_edit.text().strip(),
            patch_file=self.active_patch_file,
            overlay=self.overlay_slider.value(),
            panel_opacity=self.panel_opacity_slider.value(),
            border_opacity=self.border_opacity_slider.value(),
            language=self.settings.language,
            detail_panel_visible=self.settings.detail_panel_visible,
            icon_only=self.settings.icon_only,
            icon_size=self.settings.icon_size,
        )

    def profile_for_patch(self, patch_file: str) -> dict[str, str] | None:
        normalized = patch_file.strip().lower()
        for profile in self.skin_profiles:
            if profile["patch_file"].strip().lower() == normalized:
                return profile
        return None

    def update_profile_description(self) -> None:
        patch_file = str(self.profile_combo.currentData() or "")
        profile = self.profile_for_patch(patch_file)
        if profile is None:
            self.profile_description.setText(self.t("skin_profile_description_empty"))
        else:
            self.profile_description.setText(profile.get("concept") or profile["name"])

    def on_profile_changed(self) -> None:
        patch_file = str(self.profile_combo.currentData() or "")
        self.active_patch_file = patch_file
        if patch_file:
            self.apply_profile_defaults(patch_file)
        self.update_profile_description()
        self.update_preview()

    def apply_profile_defaults(self, patch_file: str) -> None:
        patch = load_skin_patch(patch_file)
        settings = patch.get("settings", {}) if isinstance(patch, dict) else {}
        if not isinstance(settings, dict):
            return
        blockers = [
            QSignalBlocker(self.preset_combo),
            QSignalBlocker(self.accent_edit),
            QSignalBlocker(self.font_color_edit),
            QSignalBlocker(self.background_edit),
            QSignalBlocker(self.overlay_slider),
            QSignalBlocker(self.panel_opacity_slider),
            QSignalBlocker(self.border_opacity_slider),
        ]

        preset = str(settings.get("preset", "")).strip()
        if preset in SKIN_PRESETS:
            self.preset_combo.setCurrentText(preset)

        accent = str(settings.get("accent", "")).strip()
        if is_hex_color(accent):
            self.accent_edit.setText(accent)
            self.update_accent_preview()

        background = str(settings.get("background_image", "")).strip()
        if background:
            self.background_edit.setText(background)

        font_color = str(settings.get("font_color", "")).strip()
        if is_hex_color(font_color):
            self.font_color_edit.setText(font_color)
            self.update_font_color_preview()

        try:
            if "overlay" in settings:
                self.overlay_slider.setValue(max(0, min(95, int(settings["overlay"]))))
        except (TypeError, ValueError):
            pass

        try:
            if "panel_opacity" in settings:
                self.panel_opacity_slider.setValue(max(0, min(100, int(settings["panel_opacity"]))))
        except (TypeError, ValueError):
            pass

        try:
            if "border_opacity" in settings:
                self.border_opacity_slider.setValue(max(0, min(100, int(settings["border_opacity"]))))
        except (TypeError, ValueError):
            pass
        del blockers
        self.update_overlay_label(update_preview=False)
        self.update_panel_opacity_label(update_preview=False)
        self.update_border_opacity_label(update_preview=False)
        self.update_accent_preview(update_preview=False)
        self.update_font_color_preview(update_preview=False)

    def update_preview(self) -> None:
        if hasattr(self, "preview_widget"):
            self.preview_widget.set_settings(self.current_settings(), self.language)

    def on_preset_changed(self, preset: str) -> None:
        self.accent_edit.setText(SKIN_PRESETS[preset]["accent"])
        self.update_accent_preview()
        self.update_preview()

    def choose_accent(self) -> None:
        color = QColorDialog.getColor(qcolor(self.accent_edit.text()), self, self.t("choose_accent_title"))
        if color.isValid():
            self.accent_edit.setText(color.name())
            self.update_accent_preview()

    def choose_font_color(self) -> None:
        base = self.font_color_edit.text().strip()
        if not is_hex_color(base):
            base = SKIN_PRESETS.get(self.preset_combo.currentText(), SKIN_PRESETS["Arcade Dark"])["text"]
        color = QColorDialog.getColor(qcolor(base), self, self.t("choose_font_color_title"))
        if color.isValid():
            self.font_color_edit.setText(color.name())
            self.update_font_color_preview()

    def clear_font_color(self) -> None:
        self.font_color_edit.clear()
        self.update_font_color_preview()

    def choose_background(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("choose_background_title"),
            str(Path.home()),
            self.t("image_filter"),
        )
        if path:
            self.background_edit.setText(path)

    def clear_background(self) -> None:
        self.background_edit.clear()
        self.update_preview()

    def update_overlay_label(self, _value: int | None = None, *, update_preview: bool = True) -> None:
        self.overlay_label.setText(f"{self.overlay_slider.value()}%")
        if update_preview:
            self.update_preview()

    def update_panel_opacity_label(self, _value: int | None = None, *, update_preview: bool = True) -> None:
        self.panel_opacity_label.setText(f"{self.panel_opacity_slider.value()}%")
        if update_preview:
            self.update_preview()

    def update_border_opacity_label(self, _value: int | None = None, *, update_preview: bool = True) -> None:
        self.border_opacity_label.setText(f"{self.border_opacity_slider.value()}%")
        if update_preview:
            self.update_preview()

    def update_accent_preview(self, update_preview: bool = True) -> None:
        accent = self.accent_edit.text()
        self.accent_edit.setStyleSheet(f"border-left: 18px solid {accent};")
        if update_preview:
            self.update_preview()

    def update_font_color_preview(self, update_preview: bool = True) -> None:
        color = self.font_color_edit.text().strip()
        if is_hex_color(color):
            self.font_color_edit.setStyleSheet(f"border-left: 18px solid {color};")
        else:
            self.font_color_edit.setStyleSheet("")
        if update_preview:
            self.update_preview()

    def to_settings(self) -> SkinSettings:
        return self.current_settings()


class LoadingOverlay(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.message = ""
        self.angle = 0
        self.animation_timer = QTimer(self)
        self.animation_timer.setInterval(70)
        self.animation_timer.timeout.connect(self.advance_spinner)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.hide()

    def start(self, message: str) -> None:
        self.message = message
        self.angle = 0
        if self.parentWidget() is not None:
            self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.animation_timer.start()
        self.update()

    def stop(self) -> None:
        self.animation_timer.stop()
        self.hide()

    def advance_spinner(self) -> None:
        self.angle = (self.angle + 18) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: ANN001
        del event
        window = self.window()
        skin = getattr(window, "skin", SkinSettings())
        palette = skin.palette()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        shade = qcolor(palette.get("base", palette.get("panel", "#10141c")))
        shade.setAlpha(170)
        painter.fillRect(self.rect(), shade)

        panel_width = max(280, min(420, self.width() - 48))
        panel_height = 150
        panel_rect = QRect(
            self.rect().center().x() - panel_width // 2,
            self.rect().center().y() - panel_height // 2,
            panel_width,
            panel_height,
        )
        panel_fill = qcolor(palette["panel"])
        panel_fill.setAlpha(238)
        panel_border = qcolor(palette["accent"])
        panel_border.setAlpha(230)
        painter.setPen(QPen(panel_border, 2))
        painter.setBrush(panel_fill)
        painter.drawRoundedRect(panel_rect, 10, 10)

        spinner_center = QPointF(panel_rect.center().x(), panel_rect.top() + 56)
        radius = 28
        for index in range(12):
            alpha = 45 + index * 16
            color = qcolor(palette["accent"])
            color.setAlpha(min(255, alpha))
            pen = QPen(color, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            angle = math.radians(self.angle + index * 30)
            inner = QPointF(
                spinner_center.x() + math.cos(angle) * (radius - 9),
                spinner_center.y() + math.sin(angle) * (radius - 9),
            )
            outer = QPointF(
                spinner_center.x() + math.cos(angle) * radius,
                spinner_center.y() + math.sin(angle) * radius,
            )
            painter.drawLine(inner, outer)

        painter.setPen(qcolor(palette["text"]))
        painter.setFont(QFont("Malgun Gothic", 14, QFont.Weight.Bold))
        text_rect = QRect(panel_rect.left() + 18, panel_rect.top() + 98, panel_rect.width() - 36, 32)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self.message)
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001
        event.accept()

    def keyPressEvent(self, event) -> None:  # noqa: ANN001
        event.accept()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.store = LauncherStore(DATA_PATH)
        self.store.load()
        self.skin = SkinSettings.load(SKIN_PATH)
        self.icon_provider = QFileIconProvider()
        self.selected_id: str | None = None
        self.icon_only = bool(self.skin.icon_only)
        self.pre_icon_only_size: QSize | None = None
        self.path_manually_edited = False
        self.language_actions: dict[str, QAction] = {}
        self.field_labels: dict[str, QLabel] = {}
        self.browse_buttons: list[QToolButton] = []
        self.status_title_labels: dict[str, list[QLabel]] = {key: [] for key in STATUS_DISPLAY_KEYS}
        self.status_value_labels: dict[str, list[QLabel]] = {key: [] for key in STATUS_DISPLAY_KEYS}
        self.duplicate_instance_box: QMessageBox | None = None
        self.expanded_min_width = 920
        self.collapsed_min_width = 640
        self.minimum_window_height = 600
        self.icon_cache: dict[tuple[str, int, int], QIcon] = {}
        self.fallback_icon_cache: dict[tuple[str, str, str, str, str], QIcon] = {}
        self.asset_button_icon_cache: dict[tuple[str, int, int, int], tuple[QIcon, QSize]] = {}
        self.generated_button_icon_cache: dict[tuple[str, int, tuple[tuple[str, str], ...]], tuple[QIcon, QSize]] = {}
        self.search_text_cache: dict[str, tuple[tuple[str, str, str, str], str]] = {}
        self.list_items_by_id: dict[str, QListWidgetItem] = {}
        self.process_snapshot = ProcessSnapshotIndex.build(())
        self.process_states: dict[str, ItemProcessState] = {}
        self.pending_closes: dict[str, PendingClose] = {}
        self.pending_launch_checks: dict[str, PendingLaunchCheck] = {}
        self.launch_cooldowns: dict[str, float] = {}
        self.process_scan_future: Future[ProcessScanResult] | None = None
        self.process_scan_generation = 0
        self.process_snapshot_completed_at = 0.0
        self.process_scan_busy = False
        self.process_scan_error = ""
        self._process_monitor_closed = False
        self._process_cancel_event = Event()
        self.steam_import_thread: QThread | None = None
        self.steam_import_worker: SteamImportWorker | None = None
        self._close_after_steam_import = False
        self.tray_icon: QSystemTrayIcon | None = None
        self.tray_menu: QMenu | None = None
        self.tray_restore_action: QAction | None = None
        self.tray_exit_action: QAction | None = None
        self.loading_overlay: LoadingOverlay | None = None
        self._detail_mode_animation_group: QParallelAnimationGroup | None = None
        self._resize_animation: QPropertyAnimation | None = None
        self._detail_panel_width_animation: QPropertyAnimation | None = None
        self._resize_animation_target_detail_visible: bool | None = None
        self._mode_reveal_animation: QPropertyAnimation | None = None
        self._mode_reveal_widget: QWidget | None = None
        self._icon_panel_width_lock: tuple[int, int, int, int] | None = None
        self._icon_panel_alignment_lock = None
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(140)
        self.refresh_timer.timeout.connect(self.refresh_list)
        self.process_status_timer = QTimer(self)
        self.process_status_timer.setTimerType(Qt.TimerType.CoarseTimer)
        self.process_status_timer.setInterval(PROCESS_SCAN_INTERVAL_MS)
        self.process_status_timer.timeout.connect(self.request_process_scan)

        self.setWindowTitle(APP_TITLE)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, False)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAcceptDrops(True)
        apply_launcher_icon(QApplication.instance(), self)
        self.setup_tray_icon()
        self.resize(DEFAULT_ADVANCED_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)
        self.setMinimumSize(self.expanded_min_width, self.minimum_window_height)
        self._build_ui()
        self.loading_overlay = LoadingOverlay(self.centralWidget())
        self.loading_overlay.setGeometry(self.centralWidget().rect())
        self._connect_signals()
        self.apply_skin()
        self.refresh_categories()
        self.refresh_list()
        self.set_detail_enabled(False)
        self.process_status_timer.start()
        QTimer.singleShot(0, self.request_process_scan)
        if self.icon_only:
            self.apply_icon_only_mode(True, save=False, show_status=False)
        elif not self.skin.detail_panel_visible:
            self.resize_for_detail_panel(False)

    def request_process_scan(self) -> None:
        if self._process_monitor_closed or self.process_scan_busy:
            return
        self.process_scan_busy = True
        self.process_scan_generation += 1
        items = tuple(LauncherItem(**asdict(item)) for item in self.store.items)
        self.process_scan_future = submit_daemon_future(
            build_process_scan_result,
            self.process_scan_generation,
            items,
            self._process_cancel_event.is_set,
        )
        QTimer.singleShot(25, self.poll_process_scan)

    def poll_process_scan(self) -> None:
        future = self.process_scan_future
        if future is None:
            self.process_scan_busy = False
            return
        if not future.done():
            if not self._process_monitor_closed:
                QTimer.singleShot(25, self.poll_process_scan)
            return
        self.process_scan_busy = False
        self.process_scan_future = None
        if self._process_monitor_closed:
            return
        try:
            result = future.result()
        except Exception as exc:
            self.process_scan_error = str(exc)
            return
        if not isinstance(result, ProcessScanResult):
            self.process_scan_error = "Invalid process snapshot."
            return
        self.process_scan_error = ""
        self.apply_process_scan_result(result)

    def apply_process_scan_result(self, result: ProcessScanResult) -> None:
        if result.completed_at < self.process_snapshot_completed_at:
            return
        self.process_snapshot_completed_at = result.completed_at
        self.process_snapshot = result.snapshot
        self.update_runtime_process_states(result.states, result.fingerprints)

    def setup_tray_icon(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        icon = launcher_icon()
        if icon.isNull():
            icon = self.windowIcon()

        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip(self.t("tray_tooltip"))
        self.tray_icon.activated.connect(self.on_tray_icon_activated)

        self.tray_menu = QMenu(self)
        self.tray_restore_action = QAction(self.t("tray_restore"), self)
        self.tray_exit_action = QAction(self.t("tray_exit"), self)
        self.tray_restore_action.triggered.connect(self.restore_from_tray)
        self.tray_exit_action.triggered.connect(self.exit_from_tray)
        self.tray_menu.addAction(self.tray_restore_action)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(self.tray_exit_action)
        self.tray_icon.setContextMenu(self.tray_menu)

    def hide_to_tray(self) -> None:
        if self.tray_icon is None:
            return
        if not self.tray_icon.isVisible():
            self.tray_icon.show()
        self.hide()

    def restore_from_tray(self) -> None:
        if self.tray_icon is not None:
            self.tray_icon.hide()
        self.setWindowState((self.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()

    def handle_duplicate_instance_activation(self) -> None:
        self.restore_from_tray()
        if self.duplicate_instance_box is not None and self.duplicate_instance_box.isVisible():
            self.duplicate_instance_box.raise_()
            self.duplicate_instance_box.activateWindow()
            return
        box = QMessageBox(self)
        self.duplicate_instance_box = box
        box.setObjectName("duplicateInstanceDialog")
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(self.t("duplicate_instance_title"))
        box.setText(self.t("duplicate_instance_message"))
        box.setStandardButtons(QMessageBox.StandardButton.Ok)

        def cleanup_duplicate_box(_result: int) -> None:
            if self.duplicate_instance_box is box:
                self.duplicate_instance_box = None
            box.deleteLater()

        box.finished.connect(cleanup_duplicate_box)
        box.open()

    def exit_from_tray(self) -> None:
        if self.tray_icon is not None:
            self.tray_icon.hide()
        self.close()

    def on_tray_icon_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in {
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        }:
            self.restore_from_tray()

    def changeEvent(self, event) -> None:  # noqa: ANN001
        super().changeEvent(event)
        if event.type() != QEvent.Type.WindowStateChange:
            return
        if self.isMaximized() or self.isFullScreen():
            self.showNormal()
        elif self.isMinimized():
            QTimer.singleShot(0, self.hide_to_tray)

    def resizeEvent(self, event) -> None:  # noqa: ANN001
        super().resizeEvent(event)
        if self.loading_overlay is not None and self.centralWidget() is not None:
            self.loading_overlay.setGeometry(self.centralWidget().rect())
        self.apply_window_corner_mask()

    def closeEvent(self, event) -> None:  # noqa: ANN001
        if self.tray_icon is not None:
            self.tray_icon.hide()
        self.process_status_timer.stop()
        self._process_monitor_closed = True
        self._process_cancel_event.set()
        if self.process_scan_future is not None:
            self.process_scan_future.cancel()
        for pending_launch in self.pending_launch_checks.values():
            pending_launch.future.cancel()
        self.pending_launch_checks.clear()
        thread = self.steam_import_thread
        if thread is not None and thread.isRunning():
            self._close_after_steam_import = True
            thread.requestInterruption()
            thread.quit()
            event.ignore()
            return
        super().closeEvent(event)

    def eventFilter(self, watched: QObject, event) -> bool:  # noqa: ANN001
        event_type = event.type()
        if self.icon_only and event_type in {
            QEvent.Type.DragEnter,
            QEvent.Type.DragMove,
            QEvent.Type.Drop,
            QEvent.Type.DragLeave,
        }:
            if hasattr(self, "list_widget"):
                self.list_widget.set_drag_highlight_active(False)
            return super().eventFilter(watched, event)

        if event_type in {QEvent.Type.DragEnter, QEvent.Type.DragMove}:
            paths = dropped_local_paths(event.mimeData())
            if paths:
                if hasattr(self, "list_widget"):
                    self.list_widget.set_drag_highlight_active(True)
                event.acceptProposedAction()
                return True

        if event_type == QEvent.Type.Drop:
            paths = dropped_local_paths(event.mimeData())
            if paths:
                if hasattr(self, "list_widget"):
                    self.list_widget.set_drag_highlight_active(False)
                self.add_paths(paths)
                event.acceptProposedAction()
                return True

        if event_type == QEvent.Type.DragLeave and hasattr(self, "list_widget"):
            self.list_widget.set_drag_highlight_active(False)

        return super().eventFilter(watched, event)

    def keyPressEvent(self, event) -> None:  # noqa: ANN001
        if self.icon_only and event.key() == Qt.Key.Key_Escape:
            self.apply_icon_only_mode(False, save=True, show_status=True)
            event.accept()
            return
        super().keyPressEvent(event)

    def dragEnterEvent(self, event) -> None:  # noqa: ANN001
        if self.icon_only:
            self.list_widget.set_drag_highlight_active(False)
            event.ignore()
            return
        if dropped_local_paths(event.mimeData()):
            self.list_widget.set_drag_highlight_active(True)
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:  # noqa: ANN001
        if self.icon_only:
            self.list_widget.set_drag_highlight_active(False)
            event.ignore()
            return
        if dropped_local_paths(event.mimeData()):
            self.list_widget.set_drag_highlight_active(True)
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:  # noqa: ANN001
        self.list_widget.set_drag_highlight_active(False)
        if self.icon_only:
            event.ignore()
            return
        paths = dropped_local_paths(event.mimeData())
        if paths:
            self.add_paths(paths)
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def show_loading_overlay(self, message: str) -> None:
        if self.loading_overlay is None:
            return
        self.loading_overlay.start(message)

    def hide_loading_overlay(self) -> None:
        if self.loading_overlay is not None:
            self.loading_overlay.stop()

    def apply_window_corner_mask(self) -> None:
        ui = skin_ui_patch(self.skin)
        radius = int_patch_value(ui, "window_corner_radius", DEFAULT_WINDOW_CORNER_RADIUS, 0, 40)
        if radius <= 0:
            self.clearMask()
            return
        size = self.size()
        if size.width() <= 0 or size.height() <= 0:
            return

        mask = QBitmap(size)
        mask.fill(Qt.GlobalColor.color0)
        painter = QPainter(mask)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(Qt.GlobalColor.color1)
        painter.drawRoundedRect(0, 0, size.width(), size.height(), radius, radius)
        painter.end()
        self.setMask(mask)

    def _build_ui(self) -> None:
        root = BackgroundWidget(self.skin)
        root.setObjectName("rootWidget")
        self.root_widget = root
        shell_layout = QVBoxLayout(root)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        self.shell_layout = shell_layout
        self.setCentralWidget(root)

        self.title_bar = self._build_title_bar()
        shell_layout.addWidget(self.title_bar)

        content_area = QWidget()
        content_area.setObjectName("contentArea")
        self.content_area = content_area
        root_layout = QHBoxLayout(content_area)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(14)
        self.root_layout = root_layout
        shell_layout.addWidget(content_area, 1)

        main_panel = QFrame()
        main_panel.setObjectName("mainPanel")
        self.main_panel = main_panel
        main_layout = QVBoxLayout(main_panel)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)
        self.main_layout = main_layout

        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(10)
        self.body_row = body_row

        self.side_toolbar = QFrame()
        self.side_toolbar.setObjectName("sideToolbar")
        side_toolbar_layout = QVBoxLayout(self.side_toolbar)
        side_toolbar_layout.setContentsMargins(0, 0, 0, 0)
        side_toolbar_layout.setSpacing(8)
        self.side_toolbar_layout = side_toolbar_layout

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search name, path, or category")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMinimumHeight(36)
        self.search_edit.setMinimumWidth(260)

        self.search_button = self._tool_button("Search", QStyle.StandardPixmap.SP_FileDialogContentsView)
        self.search_button.setCheckable(False)
        self.search_menu = QMenu(self.search_button)
        self.search_widget_action = QWidgetAction(self.search_menu)
        self.search_widget_action.setDefaultWidget(self.search_edit)
        self.search_menu.addAction(self.search_widget_action)
        self.search_menu.aboutToShow.connect(lambda: self.search_edit.setFocus(Qt.FocusReason.PopupFocusReason))

        self.category_filter = QComboBox()
        self.category_filter.setMinimumHeight(36)
        self.category_filter.setMinimumWidth(160)
        self.category_filter.setVisible(False)

        self.category_button = self._tool_button("Category", QStyle.StandardPixmap.SP_FileDialogListView)
        self.category_button.setCheckable(False)
        self.category_menu = QMenu(self.category_button)

        self.edit_button = QToolButton()
        self.edit_button.setText("Edit")
        self.edit_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
        self.edit_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.edit_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.edit_button.setMinimumHeight(36)

        self.edit_menu = QMenu(self.edit_button)
        self.add_uri_action = QAction(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton), "Add URI", self)
        self.steam_status_action = QAction("Check Steam login status", self)
        self.remove_action = QAction(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon), "Remove selected", self)
        self.startup_action = QAction("Run at Windows startup", self)
        self.startup_action.setCheckable(True)
        self.startup_action.setChecked(is_startup_enabled())
        self.startup_action.setEnabled(WINDOWS)
        self.icon_only_action = QAction("Icon-only mode", self)
        self.icon_only_action.setCheckable(True)
        self.icon_only_action.setChecked(self.icon_only)
        self.language_menu = QMenu(self.edit_button)
        for code, label in SUPPORTED_LANGUAGES.items():
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(self.skin.language == code)
            action.triggered.connect(lambda checked=False, code=code: self.set_language(code))
            self.language_actions[code] = action
            self.language_menu.addAction(action)
        self.edit_menu.addAction(self.add_uri_action)
        self.edit_menu.addAction(self.steam_status_action)
        self.edit_menu.addMenu(self.language_menu)
        self.edit_menu.addSeparator()
        self.edit_menu.addAction(self.icon_only_action)
        self.edit_menu.addSeparator()
        self.edit_menu.addAction(self.remove_action)
        self.edit_menu.addSeparator()
        self.edit_menu.addAction(self.startup_action)
        self.edit_button.setMenu(self.edit_menu)

        self.skin_button = self._tool_button("Skin", QStyle.StandardPixmap.SP_DialogResetButton)
        self.steam_import_button = self._tool_button("Import Steam", QStyle.StandardPixmap.SP_DriveHDIcon)
        self.detail_toggle_button = self._tool_button("Hide details", QStyle.StandardPixmap.SP_FileDialogDetailedView)
        self.detail_toggle_button.setCheckable(True)
        self.detail_toggle_button.setChecked(self.skin.detail_panel_visible)

        self.icon_size_decrease_button = QToolButton()
        self.icon_size_decrease_button.setText("-")
        self.icon_size_decrease_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.icon_size_increase_button = QToolButton()
        self.icon_size_increase_button.setText("+")
        self.icon_size_increase_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)

        for button in [
            self.search_button,
            self.category_button,
            self.steam_import_button,
            self.detail_toggle_button,
            self.skin_button,
            self.edit_button,
            self.icon_size_decrease_button,
            self.icon_size_increase_button,
        ]:
            side_toolbar_layout.addWidget(button)
        side_toolbar_layout.addStretch(1)

        self.list_widget = AppListWidget()
        self.list_widget.setObjectName("appList")
        self.list_widget.setViewMode(QListWidget.ViewMode.IconMode)
        self.list_widget.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list_widget.setMovement(QListWidget.Movement.Static)
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.list_widget.setIconSize(QSize(DEFAULT_ICON_SIZE, DEFAULT_ICON_SIZE))
        self.list_widget.setGridSize(QSize(88, 78))
        self.list_widget.setSpacing(8)
        self.list_widget.setUniformItemSizes(True)
        self.list_widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        for drop_target in (
            root,
            content_area,
            main_panel,
            self.side_toolbar,
            self.list_widget,
            self.list_widget.viewport(),
        ):
            drop_target.setAcceptDrops(True)
            drop_target.installEventFilter(self)
        body_row.addWidget(self.side_toolbar)
        body_row.addWidget(self.list_widget, 1)
        main_layout.addLayout(body_row, 1)

        self.compact_action_bar = self._build_compact_action_bar()
        main_layout.addWidget(self.compact_action_bar)

        root_layout.addWidget(main_panel, 1)
        self.detail_panel = self._build_detail_panel()
        root_layout.addWidget(self.detail_panel)

        self.retranslate_ui(update_status=False)
        self.apply_detail_panel_visibility(save=False, show_status=False)
        self.statusBar().setObjectName("resizeStatusBar")
        self.statusBar().messageChanged.connect(self.update_status_display)
        self.statusBar().showMessage(self.t("status_ready"))

    def _build_title_bar(self) -> QFrame:
        bar = WindowTitleBar()
        bar.setObjectName("titleBar")
        bar.setFixedHeight(46)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 6, 12, 0)
        layout.setSpacing(10)
        self.title_bar_layout = layout

        self.app_title_label = QLabel(APP_DISPLAY_TITLE)
        self.app_title_label.setObjectName("appTitle")
        self.app_title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.app_title_label)
        layout.addStretch(1)

        self.close_button = QPushButton("X")
        self.close_button.setObjectName("windowCloseButton")
        self.close_button.setFixedSize(36, 32)
        self.close_button.setToolTip(self.t("close"))
        self.icon_only_restore_button = QPushButton()
        self.icon_only_restore_button.setObjectName("iconOnlyRestoreButton")
        self.icon_only_restore_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarNormalButton))
        self.icon_only_restore_button.setFixedSize(36, 32)
        self.icon_only_restore_button.setToolTip(self.t("icon_only_restore_tooltip"))
        self.icon_only_restore_button.setVisible(False)
        layout.addWidget(self.icon_only_restore_button)
        layout.addWidget(self.close_button)

        return bar

    def _build_compact_action_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("compactActionBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.compact_status_panel = self._build_status_display("compactStatusDisplay", STATUS_DISPLAY_KEYS, columns=4)

        self.compact_save_button = self._button("Save", QStyle.StandardPixmap.SP_DialogSaveButton)
        self.compact_run_button = self._button("Run", QStyle.StandardPixmap.SP_MediaPlay)
        self.compact_remove_button = self._button("Remove", QStyle.StandardPixmap.SP_TrashIcon)
        self.compact_location_button = self._button("Location", QStyle.StandardPixmap.SP_DirOpenIcon)

        layout.addWidget(self.compact_status_panel, 1)
        for button in [
            self.compact_save_button,
            self.compact_run_button,
            self.compact_remove_button,
            self.compact_location_button,
        ]:
            button.setText("")
            button.setIconSize(QSize(ACTION_ICON_SIZE, ACTION_ICON_SIZE))
            layout.addWidget(button)
        return bar

    def _build_detail_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("detailPanel")
        panel.setFixedWidth(370)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        self.panel_title_label = QLabel("Selected Item")
        self.panel_title_label.setObjectName("panelTitle")
        layout.addWidget(self.panel_title_label)

        self.name_edit = QLineEdit()
        self.path_edit = QLineEdit()
        self.shortcut_path_edit = QLineEdit()
        self.arguments_edit = QLineEdit()
        self.working_dir_edit = QLineEdit()
        self.icon_path_edit = QLineEdit()
        self.category_edit = QComboBox()
        self.category_edit.setEditable(True)
        self.favorite_check = QCheckBox("Favorite")
        self.allow_multiple_check = QCheckBox("Allow multiple launches")
        self.allow_multiple_check.setToolTip(self.t("allow_multiple_instances_hint"))
        for hidden_control in [
            self.shortcut_path_edit,
            self.arguments_edit,
            self.working_dir_edit,
            self.icon_path_edit,
            self.favorite_check,
        ]:
            hidden_control.setVisible(False)

        layout.addLayout(self._field_with_browse("Name", self.name_edit))
        layout.addLayout(self._field_with_browse("Target path / executable / URI", self.path_edit, self.browse_path))

        self.category_label = QLabel("Category")
        layout.addWidget(self.category_label)
        layout.addWidget(self.category_edit)
        layout.addWidget(self.allow_multiple_check)

        button_grid = QGridLayout()
        button_grid.setHorizontalSpacing(10)
        button_grid.setVerticalSpacing(8)
        self.save_button = self._button("Save", QStyle.StandardPixmap.SP_DialogSaveButton)
        self.run_button = self._button("Run", QStyle.StandardPixmap.SP_MediaPlay)
        self.remove_button = self._button("Remove", QStyle.StandardPixmap.SP_TrashIcon)
        self.location_button = self._button("Location", QStyle.StandardPixmap.SP_DirOpenIcon)
        button_grid.addWidget(self.save_button, 0, 0)
        button_grid.addWidget(self.run_button, 0, 1)
        button_grid.addWidget(self.remove_button, 1, 0)
        button_grid.addWidget(self.location_button, 1, 1)
        layout.addLayout(button_grid)

        self.hint_label = QLabel("Double-click an icon or press Run to launch the selected item.")
        self.hint_label.setWordWrap(True)
        self.hint_label.setObjectName("hint")
        layout.addWidget(self.hint_label)
        layout.addStretch(1)
        self.detail_status_panel = self._build_status_display("detailStatusDisplay", ("search", "icon_size"), columns=2)
        layout.addWidget(self.detail_status_panel)

        return panel

    def _build_status_display(self, object_name: str, keys: tuple[str, ...], columns: int) -> QFrame:
        panel = QFrame()
        panel.setObjectName(object_name)
        panel.setMinimumHeight(42)
        layout = QGridLayout(panel)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setHorizontalSpacing(6)
        layout.setVerticalSpacing(5)

        columns = max(1, columns)
        for index, key in enumerate(keys):
            cell = QFrame()
            cell.setObjectName("statusDisplayCell")
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(8, 2, 8, 2)
            cell_layout.setSpacing(0)

            title = QLabel()
            title.setObjectName("statusDisplayName")
            title.setMinimumWidth(0)
            title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

            value = QLabel()
            value.setObjectName("statusDisplayValue")
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(False)
            value.setMinimumWidth(0)
            value.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

            cell_layout.addWidget(title)
            cell_layout.addWidget(value)
            row, column = divmod(index, columns)
            layout.addWidget(cell, row, column)
            layout.setColumnStretch(column, 1)
            self.status_title_labels[key].append(title)
            self.status_value_labels[key].append(value)

        return panel

    def _field_with_browse(
        self,
        label: str,
        edit: QLineEdit,
        browse_handler: Callable[[], None] | None = None,
    ) -> QVBoxLayout:
        outer = QVBoxLayout()
        outer.setSpacing(5)
        label_widget = QLabel(label)
        self.field_labels[label] = label_widget
        outer.addWidget(label_widget)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(edit, 1)
        if browse_handler:
            button = QToolButton()
            button.setText("...")
            button.setFixedSize(42, 42)
            button.clicked.connect(browse_handler)
            self.browse_buttons.append(button)
            row.addWidget(button)
        outer.addLayout(row)
        return outer

    def _tool_button(self, text: str, standard_icon: QStyle.StandardPixmap) -> QPushButton:
        button = QPushButton(text)
        button.setIcon(self.style().standardIcon(standard_icon))
        button.setMinimumHeight(40)
        return button

    def _button(self, text: str, standard_icon: QStyle.StandardPixmap) -> QPushButton:
        button = QPushButton(text)
        button.setIcon(self.style().standardIcon(standard_icon))
        button.setMinimumHeight(38)
        return button

    def _localized_button_asset_path(self, prefix: str, key: str) -> Path | None:
        assets = skin_asset_patch(self.skin)
        language = self.skin.language
        candidates = [
            f"{prefix}_{key}_{language}",
            f"{prefix}_{key}",
        ]
        if prefix == "button_label":
            candidates.extend(
                [
                    f"label_{key}_{language}",
                    f"label_{key}",
                    f"action_{key}_{language}",
                    f"action_{key}",
                ]
            )
        elif prefix == "button_icon":
            candidates.extend(
                [
                    f"icon_{key}_{language}",
                    f"icon_{key}",
                ]
            )
        for candidate in candidates:
            asset_path = skin_asset_path(assets.get(candidate, ""))
            if asset_path is not None:
                return asset_path
        return None

    def _icon_from_asset(self, path: Path, max_height: int) -> tuple[QIcon, QSize] | None:
        try:
            stat = path.stat()
        except OSError:
            return None
        cache_key = (str(path), int(stat.st_mtime_ns), int(stat.st_size), max_height)
        cached = self.asset_button_icon_cache.get(cache_key)
        if cached is not None:
            return cached

        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return None
        width = pixmap.width()
        height = pixmap.height()
        if height > max_height and height > 0:
            scale = max_height / height
            width = max(1, int(width * scale))
            height = max_height
        icon = (QIcon(pixmap), QSize(width, height))
        store_capped_cache(self.asset_button_icon_cache, cache_key, icon, BUTTON_ICON_CACHE_LIMIT)
        return icon

    def _button_icon_size(self, max_height: int, minimum: int = STANDARD_FALLBACK_ICON_SIZE) -> int:
        return max(minimum, max_height)

    def _palette_icon_colors(self) -> tuple[QColor, QColor, QColor, QColor, QColor]:
        palette = self.skin.palette()
        text = qcolor(palette["text"])
        accent = qcolor(palette["accent"])
        button = qcolor(palette["button"])
        panel_alt = qcolor(palette["panel_alt"])
        muted = qcolor(palette["muted"])
        return text, accent, button, panel_alt, muted

    def _letter_badge_icon(self, letter: str, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.skin.palette()
        fill = qcolor(palette["selection"])
        border = qcolor(palette["accent"])
        text = qcolor(palette["text"])

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRect(1, 1, size - 2, size - 2)
        painter.setBrush(fill)
        painter.setPen(border)
        painter.drawRoundedRect(rect, max(5, size // 4), max(5, size // 4))
        painter.setPen(text)
        painter.setFont(QFont("Segoe UI", max(10, int(size * 0.52)), QFont.Weight.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, letter)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _gear_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.skin.palette()
        gear = qcolor(palette["text"])
        cutout = qcolor(palette["button"])
        center = size / 2
        outer = size * 0.43
        inner = size * 0.31
        points = QPolygonF()
        for step in range(24):
            angle = -math.pi / 2 + step * math.pi / 12
            radius = outer if step % 3 == 1 else inner
            points.append(QPointF(center + math.cos(angle) * radius, center + math.sin(angle) * radius))

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gear)
        painter.drawPolygon(points)
        painter.setBrush(cutout)
        painter.drawEllipse(QPointF(center, center), size * 0.13, size * 0.13)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _icon_only_mode_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, button, panel_alt, _muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        margin = max(3, size // 7)
        rect = QRect(margin, margin, size - margin * 2, size - margin * 2)
        painter.setBrush(panel_alt)
        painter.setPen(QPen(accent, max(1.4, size / 15)))
        painter.drawRoundedRect(rect, max(4, size // 8), max(4, size // 8))

        dot_size = max(3, size // 6)
        gap = max(3, size // 8)
        start_x = rect.left() + max(4, size // 5)
        start_y = rect.top() + max(4, size // 5)
        painter.setPen(Qt.PenStyle.NoPen)
        for row in range(2):
            for column in range(2):
                dot_rect = QRect(start_x + column * (dot_size + gap), start_y + row * (dot_size + gap), dot_size, dot_size)
                painter.setBrush(accent if row == 0 and column == 0 else text)
                painter.drawRoundedRect(dot_rect, max(2, dot_size // 3), max(2, dot_size // 3))

        painter.setBrush(button)
        handle_rect = QRect(rect.right() - max(5, size // 5), rect.top() + max(5, size // 5), max(3, size // 8), rect.height() - max(10, size // 3))
        painter.drawRoundedRect(handle_rect, max(2, size // 18), max(2, size // 18))
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _search_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.skin.palette()
        pen = qcolor(palette["text"])

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        stroke = max(2, size // 10)
        painter.setPen(QPen(pen, stroke))
        lens = QRect(size // 5, size // 5, size // 2, size // 2)
        painter.drawEllipse(lens)
        painter.drawLine(int(size * 0.63), int(size * 0.63), int(size * 0.84), int(size * 0.84))
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _category_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.skin.palette()
        pen = qcolor(palette["text"])

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        margin = max(4, size // 5)
        row_gap = max(5, size // 4)
        for row in range(3):
            y = margin + row * row_gap
            painter.drawRoundedRect(QRect(margin, y - 2, max(4, size // 6), max(4, size // 6)), 2, 2)
            painter.drawLine(margin + size // 4, y, size - margin, y)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _save_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, button, panel_alt, muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        margin = max(3, size // 7)
        rect = QRect(margin, margin, size - margin * 2, size - margin * 2)
        painter.setBrush(button)
        painter.setPen(QPen(accent, max(1.5, size / 14)))
        painter.drawRoundedRect(rect, max(3, size // 8), max(3, size // 8))

        label = QRect(rect.left() + max(4, size // 6), rect.top() + max(3, size // 8), rect.width() // 2, rect.height() // 4)
        painter.setBrush(panel_alt)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(label, max(2, size // 14), max(2, size // 14))

        slot = QRect(rect.left() + max(4, size // 6), rect.center().y(), rect.width() - max(8, size // 3), rect.height() // 4)
        painter.setBrush(muted)
        painter.drawRoundedRect(slot, max(2, size // 15), max(2, size // 15))
        painter.setPen(QPen(text, max(1.2, size / 18)))
        painter.drawLine(slot.left() + max(2, size // 12), slot.center().y(), slot.right() - max(2, size // 12), slot.center().y())
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _run_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, button, _panel_alt, _muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(button)
        painter.setPen(QPen(accent, max(1.5, size / 15)))
        painter.drawEllipse(QPointF(size / 2, size / 2), size * 0.40, size * 0.40)
        triangle = QPolygonF(
            [
                QPointF(size * 0.41, size * 0.30),
                QPointF(size * 0.41, size * 0.70),
                QPointF(size * 0.72, size * 0.50),
            ]
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(text)
        painter.drawPolygon(triangle)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _remove_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, _button, panel_alt, _muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        stroke = max(1.8, size / 14)
        body = QRect(int(size * 0.30), int(size * 0.34), int(size * 0.40), int(size * 0.46))
        painter.setBrush(panel_alt)
        painter.setPen(QPen(accent, stroke))
        painter.drawRoundedRect(body, max(3, size // 12), max(3, size // 12))
        painter.setPen(QPen(text, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(size * 0.25), int(size * 0.28), int(size * 0.75), int(size * 0.28))
        painter.drawLine(int(size * 0.42), int(size * 0.20), int(size * 0.58), int(size * 0.20))
        painter.drawLine(int(size * 0.46), int(size * 0.44), int(size * 0.46), int(size * 0.70))
        painter.drawLine(int(size * 0.54), int(size * 0.44), int(size * 0.54), int(size * 0.70))
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _location_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, button, _panel_alt, _muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        folder = QPolygonF(
            [
                QPointF(size * 0.13, size * 0.32),
                QPointF(size * 0.38, size * 0.32),
                QPointF(size * 0.45, size * 0.40),
                QPointF(size * 0.87, size * 0.40),
                QPointF(size * 0.80, size * 0.78),
                QPointF(size * 0.16, size * 0.78),
            ]
        )
        painter.setBrush(button)
        painter.setPen(QPen(accent, max(1.5, size / 14)))
        painter.drawPolygon(folder)
        painter.setPen(QPen(text, max(1.5, size / 16), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(size * 0.30), int(size * 0.58), int(size * 0.70), int(size * 0.58))
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _skin_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, button, panel_alt, muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(accent, max(1.4, size / 16)))
        painter.setBrush(button)
        painter.drawRoundedRect(QRect(int(size * 0.17), int(size * 0.22), int(size * 0.58), int(size * 0.56)), max(4, size // 6), max(4, size // 6))

        for color, x, y in [
            (accent, 0.32, 0.39),
            (text, 0.55, 0.37),
            (muted, 0.41, 0.60),
        ]:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(size * x, size * y), size * 0.07, size * 0.07)

        painter.setBrush(panel_alt)
        painter.setPen(QPen(accent, max(1.2, size / 18)))
        painter.drawEllipse(QPointF(size * 0.67, size * 0.62), size * 0.10, size * 0.10)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _add_uri_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, _button, panel_alt, _muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        stroke = max(2.0, size / 12)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(text, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawRoundedRect(QRect(int(size * 0.16), int(size * 0.32), int(size * 0.38), int(size * 0.25)), size // 8, size // 8)
        painter.drawRoundedRect(QRect(int(size * 0.46), int(size * 0.43), int(size * 0.38), int(size * 0.25)), size // 8, size // 8)
        painter.setPen(QPen(accent, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(size * 0.40), int(size * 0.52), int(size * 0.60), int(size * 0.44))

        badge = QRect(int(size * 0.57), int(size * 0.06), int(size * 0.36), int(size * 0.36))
        painter.setBrush(panel_alt)
        painter.setPen(QPen(accent, max(1.5, size / 16)))
        painter.drawEllipse(badge)
        painter.setPen(QPen(text, max(1.7, size / 13), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(badge.center().x() - badge.width() // 5, badge.center().y(), badge.center().x() + badge.width() // 5, badge.center().y())
        painter.drawLine(badge.center().x(), badge.center().y() - badge.height() // 5, badge.center().x(), badge.center().y() + badge.height() // 5)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _startup_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, _button, _panel_alt, _muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        stroke = max(2.0, size / 11)
        painter.setPen(QPen(accent, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRect(int(size * 0.22), int(size * 0.24), int(size * 0.56), int(size * 0.56)), 215 * 16, 290 * 16)
        painter.setPen(QPen(text, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(size // 2, int(size * 0.14), size // 2, int(size * 0.46))
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _steam_status_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        text, accent, button, panel_alt, _muted = self._palette_icon_colors()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(button)
        painter.setPen(QPen(accent, max(1.5, size / 15)))
        painter.drawEllipse(QPointF(size * 0.38, size * 0.42), size * 0.22, size * 0.22)
        painter.drawRoundedRect(QRect(int(size * 0.20), int(size * 0.62), int(size * 0.36), int(size * 0.18)), size // 10, size // 10)
        painter.setBrush(panel_alt)
        painter.drawEllipse(QPointF(size * 0.68, size * 0.62), size * 0.18, size * 0.18)
        painter.setPen(QPen(text, max(1.8, size / 13), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(size * 0.59), int(size * 0.62), int(size * 0.66), int(size * 0.70))
        painter.drawLine(int(size * 0.66), int(size * 0.70), int(size * 0.78), int(size * 0.52))
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _icon_size_adjust_icon(self, sign: str, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height, ICON_SIZE_BADGE_ICON_SIZE)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.skin.palette()
        icon_fill = qcolor(palette["button"])
        icon_border = qcolor(palette["muted"])
        badge_fill = qcolor(palette["panel_alt"])
        badge_fill.setAlpha(235)
        badge_border = qcolor(palette["accent"])
        badge_text = qcolor(palette["text"])

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        base = QRect(int(size * 0.10), int(size * 0.30), int(size * 0.62), int(size * 0.60))
        painter.setBrush(icon_fill)
        painter.setPen(QPen(icon_border, max(1, size // 13)))
        painter.drawRoundedRect(base, max(3, size // 8), max(3, size // 8))

        inner = base.adjusted(max(4, size // 7), max(4, size // 7), -max(4, size // 7), -max(4, size // 7))
        painter.setPen(QPen(qcolor(palette["accent"]), max(1, size // 15)))
        painter.drawLine(inner.left(), inner.center().y(), inner.center().x(), inner.bottom())
        painter.drawLine(inner.center().x(), inner.bottom(), inner.right(), inner.top())

        badge_size = max(16, int(size * 0.58))
        badge = QRect(size - badge_size - 1, 1, badge_size, badge_size)
        painter.setBrush(badge_fill)
        painter.setPen(QPen(badge_border, max(2, size // 12)))
        painter.drawRoundedRect(badge, max(4, badge_size // 4), max(4, badge_size // 4))
        painter.setPen(QPen(badge_text, max(2, size // 10), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx = badge.center().x()
        cy = badge.center().y()
        arm = max(4, badge_size // 3)
        painter.drawLine(cx - arm, cy, cx + arm, cy)
        if sign == "+":
            painter.drawLine(cx, cy - arm, cx, cy + arm)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _add_grid_item_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height, ICON_SIZE_BADGE_ICON_SIZE)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.skin.palette()
        fill = qcolor(palette["button"])
        fill.setAlpha(190)
        border = qcolor(palette["accent"])
        border.setAlpha(230)
        plus = qcolor(palette["text"])

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        margin = max(3, size // 12)
        rect = QRect(margin, margin, size - margin * 2, size - margin * 2)
        painter.setBrush(fill)
        border_pen = QPen(border, max(2, size // 16))
        border_pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(border_pen)
        painter.drawRoundedRect(rect, max(6, size // 7), max(6, size // 7))

        plus_pen = QPen(plus, max(3, size // 12), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(plus_pen)
        center = rect.center()
        arm = max(8, size // 4)
        painter.drawLine(center.x() - arm, center.y(), center.x() + arm, center.y())
        painter.drawLine(center.x(), center.y() - arm, center.x(), center.y() + arm)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _steam_import_button_icon(self, max_height: int) -> tuple[QIcon, QSize]:
        size = self._button_icon_size(max_height)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.skin.palette()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        badge_rect = QRect(1, 1, int(size * 0.72), int(size * 0.72))
        steam_pixmap = QPixmap()
        for candidate in STEAM_BADGE_CANDIDATES:
            steam_pixmap = QPixmap(str(candidate))
            if not steam_pixmap.isNull():
                break
        if not steam_pixmap.isNull():
            painter.drawPixmap(
                badge_rect,
                steam_pixmap.scaled(
                    badge_rect.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                ),
            )
        else:
            steam_fill = qcolor("#0b5f8f")
            steam_fill.setAlpha(245)
            painter.setPen(QPen(qcolor(palette["text"]), max(1, size // 18)))
            painter.setBrush(steam_fill)
            painter.drawEllipse(badge_rect)

            upper = QPointF(badge_rect.left() + badge_rect.width() * 0.68, badge_rect.top() + badge_rect.height() * 0.34)
            lower = QPointF(badge_rect.left() + badge_rect.width() * 0.33, badge_rect.top() + badge_rect.height() * 0.66)
            arm_pen = QPen(QColor(255, 255, 255, 245), max(2.0, size * 0.10))
            arm_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(arm_pen)
            painter.drawLine(lower, upper)
            painter.setPen(QPen(QColor(255, 255, 255, 245), max(1.2, size * 0.07)))
            painter.setBrush(steam_fill)
            painter.drawEllipse(upper, size * 0.14, size * 0.14)
            painter.drawEllipse(lower, size * 0.10, size * 0.10)

        import_rect = QRect(int(size * 0.45), int(size * 0.45), int(size * 0.52), int(size * 0.52))
        import_fill = qcolor(palette["panel_alt"])
        import_fill.setAlpha(235)
        painter.setBrush(import_fill)
        painter.setPen(QPen(qcolor(palette["accent"]), max(2, size // 14)))
        painter.drawRoundedRect(import_rect, max(4, size // 7), max(4, size // 7))

        arrow_pen = QPen(qcolor(palette["text"]), max(2, size // 10), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(arrow_pen)
        center_x = import_rect.center().x()
        top_y = import_rect.top() + max(4, import_rect.height() // 5)
        mid_y = import_rect.center().y() + max(1, import_rect.height() // 10)
        arm = max(3, import_rect.width() // 5)
        painter.drawLine(center_x, top_y, center_x, mid_y)
        painter.drawLine(center_x, mid_y, center_x - arm, mid_y - arm)
        painter.drawLine(center_x, mid_y, center_x + arm, mid_y - arm)
        tray_y = import_rect.bottom() - max(4, import_rect.height() // 5)
        painter.drawLine(center_x - arm, tray_y, center_x + arm, tray_y)
        painter.end()
        return QIcon(pixmap), QSize(size, size)

    def _generated_button_icon(self, key: str, max_height: int) -> tuple[QIcon, QSize] | None:
        palette_key = tuple(sorted(self.skin.palette().items()))
        cache_key = (key, max_height, palette_key)
        cached = self.generated_button_icon_cache.get(cache_key)
        if cached is not None:
            return cached

        icon: tuple[QIcon, QSize] | None = None
        if key == "search":
            icon = self._search_button_icon(max_height)
        elif key == "category":
            icon = self._category_button_icon(max_height)
        elif key == "icon_size_decrease":
            icon = self._icon_size_adjust_icon("-", max_height)
        elif key == "icon_size_increase":
            icon = self._icon_size_adjust_icon("+", max_height)
        elif key == "mode_easy":
            icon = self._letter_badge_icon("E", max_height)
        elif key == "mode_advanced":
            icon = self._letter_badge_icon("A", max_height)
        elif key == "edit":
            icon = self._gear_button_icon(max_height)
        elif key == "icon_only_mode":
            icon = self._icon_only_mode_button_icon(max_height)
        elif key == "add_grid_item":
            icon = self._add_grid_item_icon(max_height)
        elif key == "import_steam":
            icon = self._steam_import_button_icon(max_height)
        elif key == "save":
            icon = self._save_button_icon(max_height)
        elif key == "run":
            icon = self._run_button_icon(max_height)
        elif key in {"remove", "remove_selected"}:
            icon = self._remove_button_icon(max_height)
        elif key == "location":
            icon = self._location_button_icon(max_height)
        elif key == "skin":
            icon = self._skin_button_icon(max_height)
        elif key == "add_uri":
            icon = self._add_uri_button_icon(max_height)
        elif key == "startup":
            icon = self._startup_button_icon(max_height)
        elif key == "steam_status":
            icon = self._steam_status_button_icon(max_height)

        if icon is not None:
            store_capped_cache(self.generated_button_icon_cache, cache_key, icon, BUTTON_ICON_CACHE_LIMIT)
        return icon

    def _apply_button_visual(
        self,
        button: QPushButton | QToolButton,
        key: str,
        standard_icon: QStyle.StandardPixmap,
        *,
        label_image: bool,
        icon_image: bool,
        max_image_height: int,
        force_icon_only: bool = False,
    ) -> None:
        label = self.t(key)
        asset_path = self._localized_button_asset_path("button_label", key) if label_image else None
        if asset_path is None and icon_image:
            asset_path = self._localized_button_asset_path("button_icon", key)
        asset_icon = self._icon_from_asset(asset_path, max_image_height) if asset_path is not None else None
        if asset_icon is not None:
            icon, icon_size = asset_icon
            button.setIcon(icon)
            button.setIconSize(icon_size)
            button.setText("")
            if isinstance(button, QToolButton):
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        else:
            generated_icon = self._generated_button_icon(key, max_image_height)
            if generated_icon is not None:
                icon, icon_size = generated_icon
                button.setIcon(icon)
                button.setIconSize(icon_size)
            else:
                button.setIcon(self.style().standardIcon(standard_icon))
                button.setIconSize(QSize(STANDARD_FALLBACK_ICON_SIZE, STANDARD_FALLBACK_ICON_SIZE))
            button.setText("" if force_icon_only else label)
            if isinstance(button, QToolButton):
                button.setToolButtonStyle(
                    Qt.ToolButtonStyle.ToolButtonIconOnly
                    if force_icon_only
                    else Qt.ToolButtonStyle.ToolButtonTextBesideIcon
                )
        button.setToolTip(label)
        button.setStatusTip(label)
        button.setAccessibleName(label)

    def apply_detail_button_visuals(self) -> None:
        run_key, run_icon = self.selected_run_button_visual()
        buttons = [
            (self.save_button, "save", QStyle.StandardPixmap.SP_DialogSaveButton),
            (self.run_button, run_key, run_icon),
            (self.remove_button, "remove", QStyle.StandardPixmap.SP_TrashIcon),
            (self.location_button, "location", QStyle.StandardPixmap.SP_DirOpenIcon),
        ]
        for button, key, icon in buttons:
            self._apply_button_visual(
                button,
                key,
                icon,
                label_image=True,
                icon_image=False,
                max_image_height=DETAIL_ACTION_ICON_SIZE,
            )

    def apply_compact_button_visuals(self) -> None:
        run_key, run_icon = self.selected_run_button_visual()
        buttons = [
            (self.compact_save_button, "save", QStyle.StandardPixmap.SP_DialogSaveButton),
            (self.compact_run_button, run_key, run_icon),
            (self.compact_remove_button, "remove", QStyle.StandardPixmap.SP_TrashIcon),
            (self.compact_location_button, "location", QStyle.StandardPixmap.SP_DirOpenIcon),
        ]
        for button, key, icon in buttons:
            self._apply_button_visual(
                button,
                key,
                icon,
                label_image=False,
                icon_image=True,
                max_image_height=ACTION_ICON_SIZE,
                force_icon_only=True,
            )

    def selected_run_button_visual(self) -> tuple[str, QStyle.StandardPixmap]:
        if self.selected_id in self.pending_closes:
            return "terminating", QStyle.StandardPixmap.SP_MediaStop
        item = self.store.get(self.selected_id)
        state = self.runtime_state_for_item(item)
        if state.running:
            return "terminate", QStyle.StandardPixmap.SP_MediaStop
        if item is not None and not item.allow_multiple_instances and (
            self.launch_target_check_pending(item) or self.launch_cooldown_active(item)
        ):
            return "launch_checking", QStyle.StandardPixmap.SP_BrowserReload
        return "run", QStyle.StandardPixmap.SP_MediaPlay

    def apply_filter_button_visuals(self) -> None:
        buttons = [
            (self.search_button, "search", QStyle.StandardPixmap.SP_FileDialogContentsView),
            (self.category_button, "category", QStyle.StandardPixmap.SP_FileDialogListView),
        ]
        for button, key, icon in buttons:
            self._apply_button_visual(
                button,
                key,
                icon,
                label_image=False,
                icon_image=True,
                max_image_height=ACTION_ICON_SIZE,
                force_icon_only=True,
            )
        self.update_search_button_state()
        self.update_category_button_state()

    def apply_icon_size_button_visuals(self) -> None:
        buttons = [
            (self.icon_size_decrease_button, "icon_size_decrease", QStyle.StandardPixmap.SP_ArrowDown),
            (self.icon_size_increase_button, "icon_size_increase", QStyle.StandardPixmap.SP_ArrowUp),
        ]
        for button, key, icon in buttons:
            self._apply_button_visual(
                button,
                key,
                icon,
                label_image=False,
                icon_image=True,
                max_image_height=ICON_SIZE_BADGE_ICON_SIZE,
                force_icon_only=True,
            )
        self.icon_size_decrease_button.setToolTip(self.t("icon_size_decrease"))
        self.icon_size_decrease_button.setStatusTip(self.t("icon_size_decrease"))
        self.icon_size_decrease_button.setAccessibleName(self.t("icon_size_decrease"))
        self.icon_size_increase_button.setToolTip(self.t("icon_size_increase"))
        self.icon_size_increase_button.setStatusTip(self.t("icon_size_increase"))
        self.icon_size_increase_button.setAccessibleName(self.t("icon_size_increase"))

    def apply_edit_menu_action_icons(self) -> None:
        actions = [
            (self.add_uri_action, "add_uri", QStyle.StandardPixmap.SP_DialogOpenButton),
            (self.steam_status_action, "steam_status", QStyle.StandardPixmap.SP_DialogApplyButton),
            (self.icon_only_action, "icon_only_mode", QStyle.StandardPixmap.SP_TitleBarNormalButton),
            (self.remove_action, "remove_selected", QStyle.StandardPixmap.SP_TrashIcon),
            (self.startup_action, "startup", QStyle.StandardPixmap.SP_BrowserReload),
        ]
        for action, key, standard_icon in actions:
            generated_icon = self._generated_button_icon(key, ACTION_ICON_SIZE)
            if generated_icon is not None:
                action.setIcon(generated_icon[0])
            else:
                action.setIcon(self.style().standardIcon(standard_icon))

    def _connect_signals(self) -> None:
        self.search_edit.textChanged.connect(self.schedule_refresh_list)
        self.search_edit.textChanged.connect(lambda text: self.update_search_button_state())
        self.search_button.clicked.connect(self.show_search_menu)
        self.category_button.clicked.connect(self.show_category_menu)
        self.steam_import_button.clicked.connect(self.import_steam_games)
        self.category_filter.currentIndexChanged.connect(self.on_category_filter_changed)
        self.path_edit.textEdited.connect(self.mark_path_manually_edited)
        self.add_uri_action.triggered.connect(self.add_uri_dialog)
        self.steam_status_action.triggered.connect(self.show_steam_login_status)
        self.remove_action.triggered.connect(self.remove_selected)
        self.startup_action.triggered.connect(self.toggle_startup)
        self.icon_only_action.toggled.connect(lambda checked: self.apply_icon_only_mode(checked, save=True, show_status=True))
        self.skin_button.clicked.connect(self.open_skin_dialog)
        self.detail_toggle_button.toggled.connect(self.toggle_detail_panel)
        self.icon_size_decrease_button.clicked.connect(lambda: self.adjust_icon_size(-1))
        self.icon_size_increase_button.clicked.connect(lambda: self.adjust_icon_size(1))
        self.icon_only_restore_button.clicked.connect(
            lambda: self.apply_icon_only_mode(False, save=True, show_status=True)
        )
        self.close_button.clicked.connect(self.show_close_options)
        self.list_widget.currentItemChanged.connect(self.on_selection_changed)
        self.list_widget.itemDoubleClicked.connect(self.on_list_item_double_clicked)
        self.list_widget.customContextMenuRequested.connect(self.open_context_menu)

        self.save_button.clicked.connect(self.save_selected)
        self.run_button.clicked.connect(self.activate_selected)
        self.remove_button.clicked.connect(self.remove_selected)
        self.location_button.clicked.connect(self.open_location)
        self.compact_save_button.clicked.connect(self.save_selected)
        self.compact_run_button.clicked.connect(self.activate_selected)
        self.compact_remove_button.clicked.connect(self.remove_selected)
        self.compact_location_button.clicked.connect(self.open_location)

    def t(self, key: str, **values: Any) -> str:
        return tr_text(key, self.skin.language, **values)

    def save_skin_settings(self) -> bool:
        try:
            self.skin.save(SKIN_PATH)
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.t("save_error_title"),
                self.t("skin_save_error_message", error=exc),
            )
            return False
        return True

    def show_close_options(self) -> None:
        box = QMessageBox(self)
        box.setObjectName("closeOptionsDialog")
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(self.t("close_options_title"))
        box.setText(self.t("close_options_message"))
        minimize_button = box.addButton(self.t("close_minimize"), QMessageBox.ButtonRole.AcceptRole)
        exit_button = box.addButton(self.t("close_exit"), QMessageBox.ButtonRole.DestructiveRole)
        cancel_button = box.addButton(self.t("cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(minimize_button)
        box.setEscapeButton(cancel_button)
        try:
            box.exec()
            clicked = box.clickedButton()
        finally:
            box.deleteLater()
        if clicked == minimize_button:
            self.showMinimized()
        elif clicked == exit_button:
            self.close()

    def update_status_display(self, message: str) -> None:
        del message
        self.refresh_status_display()

    def status_display_values(self) -> dict[str, str]:
        search_text = self.search_edit.text().strip()
        category_text = self.category_filter.currentText().strip() if self.category_filter.count() else ""
        category_data = self.category_filter.currentData() if self.category_filter.count() else "__all__"
        selected_item = self.store.get(self.selected_id)
        icon_size = nearest_icon_size(self.skin.icon_size)
        icon_index = self.icon_size_index()
        if category_data in ("", None, "__all__"):
            category_status = self.t("filter_all")
        else:
            category_status = category_text or self.t("filter_all")

        if icon_index == 0:
            icon_status = self.t("status_icon_min", size=icon_size)
        elif icon_index == len(ICON_SIZE_STEPS) - 1:
            icon_status = self.t("status_icon_max", size=icon_size)
        else:
            icon_status = self.t("status_icon_current", size=icon_size)

        return {
            "search": search_text or self.t("status_value_none"),
            "category": category_status,
            "selected": selected_item.name if selected_item is not None else self.t("status_value_selected_none"),
            "icon_size": icon_status,
        }

    def refresh_status_display(self) -> None:
        titles = {
            "search": self.t("status_title_search"),
            "category": self.t("status_title_category"),
            "selected": self.t("status_title_selected"),
            "icon_size": self.t("status_title_icon_size"),
        }
        values = self.status_display_values()
        for key in STATUS_DISPLAY_KEYS:
            title = titles[key]
            value = values[key]
            tooltip = f"{title}: {value}"
            for title_label in self.status_title_labels[key]:
                title_label.setText(title)
                title_label.setToolTip(tooltip)
                title_label.setAccessibleName(title)
            for value_label in self.status_value_labels[key]:
                value_label.setText(value)
                value_label.setToolTip(tooltip)
                value_label.setAccessibleName(tooltip)

    def show_search_menu(self) -> None:
        self.search_menu.popup(self.search_button.mapToGlobal(QPoint(self.search_button.width() + 6, 0)))
        self.search_edit.setFocus(Qt.FocusReason.PopupFocusReason)
        self.search_edit.selectAll()

    def show_category_menu(self) -> None:
        self.rebuild_category_menu()
        self.category_menu.popup(self.category_button.mapToGlobal(QPoint(self.category_button.width() + 6, 0)))

    def on_category_filter_changed(self) -> None:
        self.update_category_button_state()
        self.refresh_list()

    def update_search_button_state(self) -> None:
        label = self.t("search")
        current = self.search_edit.text().strip()
        tooltip = f"{label}: {current}" if current else label
        self.search_button.setToolTip(tooltip)
        self.search_button.setStatusTip(tooltip)
        self.search_button.setAccessibleName(label)
        self.refresh_status_display()

    def update_category_button_state(self) -> None:
        label = self.t("category")
        current = self.category_filter.currentText() or self.t("filter_all")
        tooltip = f"{label}: {current}"
        self.category_button.setToolTip(tooltip)
        self.category_button.setStatusTip(tooltip)
        self.category_button.setAccessibleName(label)
        self.refresh_status_display()

    def set_category_filter(self, data: str) -> None:
        index = self.category_filter.findData(data)
        if index < 0:
            index = 0
        self.category_filter.setCurrentIndex(index)
        self.update_category_button_state()

    def rebuild_category_menu(self) -> None:
        self.category_menu.clear()
        current_data = self.category_filter.currentData()
        for index in range(self.category_filter.count()):
            text = self.category_filter.itemText(index)
            data = self.category_filter.itemData(index)
            action = QAction(text, self)
            action.setCheckable(True)
            action.setChecked(data == current_data)
            action.triggered.connect(lambda checked=False, data=data: self.set_category_filter(data))
            self.category_menu.addAction(action)

    def mark_path_manually_edited(self) -> None:
        self.path_manually_edited = True

    def retranslate_ui(self, update_status: bool = True) -> None:
        self.setWindowTitle(APP_TITLE)
        self.app_title_label.setText(APP_DISPLAY_TITLE)
        self.close_button.setToolTip(self.t("close"))
        self.close_button.setStatusTip(self.t("close"))
        self.close_button.setAccessibleName(self.t("close"))
        self.icon_only_restore_button.setToolTip(self.t("icon_only_restore_tooltip"))
        self.icon_only_restore_button.setStatusTip(self.t("icon_only_restore_tooltip"))
        self.icon_only_restore_button.setAccessibleName(self.t("icon_only_exit"))
        if self.tray_icon is not None:
            self.tray_icon.setToolTip(self.t("tray_tooltip"))
        if self.tray_restore_action is not None:
            self.tray_restore_action.setText(self.t("tray_restore"))
        if self.tray_exit_action is not None:
            self.tray_exit_action.setText(self.t("tray_exit"))
        self.search_edit.setPlaceholderText(self.t("search_placeholder"))
        self.apply_filter_button_visuals()
        self.apply_icon_size_button_visuals()
        self.edit_button.setText(self.t("edit"))
        self.skin_button.setText(self.t("skin"))
        self.apply_detail_panel_visibility(save=False, show_status=False)
        icon_size_tooltips = [
            (self.icon_size_decrease_button, "icon_size_decrease"),
            (self.icon_size_increase_button, "icon_size_increase"),
        ]
        for button, key in icon_size_tooltips:
            label = self.t(key)
            button.setToolTip(label)
            button.setStatusTip(label)
            button.setAccessibleName(label)

        self.add_uri_action.setText(self.t("add_uri"))
        self.steam_status_action.setText(self.t("steam_status"))
        self.icon_only_action.setText(self.t("icon_only_mode"))
        self.icon_only_action.setChecked(self.icon_only)
        self.remove_action.setText(self.t("remove_selected"))
        self.startup_action.setText(self.t("startup"))
        self.language_menu.setTitle(self.t("language"))
        self.apply_edit_menu_action_icons()
        for code, action in self.language_actions.items():
            action.setText(SUPPORTED_LANGUAGES[code])
            action.setChecked(self.skin.language == code)

        self.panel_title_label.setText(self.t("selected_item"))
        field_map = {
            "Name": "name",
            "Target path / executable / URI": "target_path",
            "Shortcut path (.lnk)": "shortcut_path",
            "Arguments": "arguments",
            "Working folder": "working_folder",
            "Icon source": "icon_source",
        }
        for label, key in field_map.items():
            if label in self.field_labels:
                self.field_labels[label].setText(self.t(key))
        self.category_label.setText(self.t("category"))
        self.favorite_check.setText(self.t("favorite"))
        self.allow_multiple_check.setText(self.t("allow_multiple_instances"))
        self.allow_multiple_check.setToolTip(self.t("allow_multiple_instances_hint"))
        self.save_button.setText(self.t("save"))
        self.run_button.setText(self.t("run"))
        self.remove_button.setText(self.t("remove"))
        self.location_button.setText(self.t("location"))
        compact_tooltips = [
            (self.compact_save_button, "save"),
            (self.compact_run_button, "run"),
            (self.compact_remove_button, "remove"),
            (self.compact_location_button, "location"),
        ]
        for button, key in compact_tooltips:
            label = self.t(key)
            button.setText("")
            button.setToolTip(label)
            button.setStatusTip(label)
            button.setAccessibleName(label)
        self.hint_label.setText(self.t("hint"))
        self.apply_detail_button_visuals()
        self.apply_compact_button_visuals()
        self.update_launch_controls(self.store.get(self.selected_id))
        self.update_remove_controls(self.store.get(self.selected_id))
        self.refresh_status_display()

        if update_status:
            self.statusBar().showMessage(self.t("status_ready"))

    def update_toolbar_mode_style(self, detail_visible: bool) -> None:
        icon_size = max(self.skin_button.minimumHeight(), self.edit_button.minimumHeight(), 40)
        toolbar_buttons = [
            (self.detail_toggle_button, "mode_advanced" if detail_visible else "mode_easy", QStyle.StandardPixmap.SP_FileDialogDetailedView),
            (self.steam_import_button, "import_steam", QStyle.StandardPixmap.SP_DriveHDIcon),
            (self.skin_button, "skin", QStyle.StandardPixmap.SP_DialogResetButton),
            (self.edit_button, "edit", QStyle.StandardPixmap.SP_FileDialogDetailedView),
        ]
        for button, key, icon in toolbar_buttons:
            button.setMinimumWidth(icon_size)
            button.setMaximumWidth(icon_size)
            self._apply_button_visual(
                button,
                key,
                icon,
                label_image=False,
                icon_image=True,
                max_image_height=TOOLBAR_ICON_SIZE,
                force_icon_only=True,
            )

    def detail_panel_width(self, skin: SkinSettings | None = None) -> int:
        skin = skin or self.skin
        ui = skin_ui_patch(skin)
        return int_patch_value(ui, "detail_panel_width", 370, 280, 520)

    def detail_panel_delta_width(self, skin: SkinSettings | None = None) -> int:
        skin = skin or self.skin
        ui = skin_ui_patch(skin)
        detail_width = self.detail_panel_width(skin)
        panel_spacing = int_patch_value(ui, "panel_spacing", 14, 0, 48)
        return detail_width + panel_spacing

    def fixed_size_skin_active(self, skin: SkinSettings | None = None) -> bool:
        skin = skin or self.skin
        return background_image_path(skin.background_image) is not None or skin_patch_requires_fixed_window(skin.patch_file)

    def fixed_window_size_for_detail_state(self, visible: bool | None = None, skin: SkinSettings | None = None) -> QSize:
        skin = skin or self.skin
        ui = skin_ui_patch(skin)
        detail_visible = skin.detail_panel_visible if visible is None else visible
        advanced_width = int_patch_value(ui, "advanced_window_width", DEFAULT_ADVANCED_WINDOW_WIDTH, 800, 1800)
        default_easy_width = max(self.collapsed_min_width, advanced_width - self.detail_panel_delta_width(skin))
        easy_width = int_patch_value(ui, "easy_window_width", default_easy_width, 560, advanced_width)
        height = int_patch_value(ui, "window_height", DEFAULT_WINDOW_HEIGHT, self.minimum_window_height, 1200)
        return QSize(advanced_width if detail_visible else easy_width, height)

    def should_confirm_fixed_size_skin(self, candidate: SkinSettings) -> bool:
        if not self.fixed_size_skin_active(candidate):
            return False
        if not self.fixed_size_skin_active(self.skin):
            return True
        return (
            candidate.background_image.strip() != self.skin.background_image.strip()
            or candidate.patch_file.strip() != self.skin.patch_file.strip()
        )

    def confirm_fixed_size_skin(self, candidate: SkinSettings) -> bool:
        advanced_size = self.fixed_window_size_for_detail_state(True, candidate)
        easy_size = self.fixed_window_size_for_detail_state(False, candidate)
        message = self.t(
            "fixed_skin_warning_message",
            advanced_width=advanced_size.width(),
            easy_width=easy_size.width(),
            height=advanced_size.height(),
        )
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(self.t("fixed_skin_warning_title"))
        box.setText(message)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        yes_button = box.button(QMessageBox.StandardButton.Yes)
        no_button = box.button(QMessageBox.StandardButton.No)
        if yes_button is not None:
            yes_button.setText(self.t("yes"))
        if no_button is not None:
            no_button.setText(self.t("no"))
        try:
            return box.exec() == QMessageBox.StandardButton.Yes
        finally:
            box.deleteLater()

    def apply_window_resize_policy(self) -> None:
        if self.fixed_size_skin_active():
            size = self.fixed_window_size_for_detail_state()
            self.statusBar().setSizeGripEnabled(False)
            self.setMinimumSize(size)
            self.setMaximumSize(size)
            if self.size() != size:
                self.resize(size)
            return

        self.statusBar().setSizeGripEnabled(True)
        self.setMaximumSize(16777215, 16777215)
        if self.skin.detail_panel_visible:
            min_width = self.expanded_min_width
        else:
            min_width = max(self.collapsed_min_width, self.expanded_min_width - self.detail_panel_delta_width())
        self.setMinimumSize(min_width, self.minimum_window_height)

    def update_window_minimum_for_detail_state(self) -> None:
        self.apply_window_resize_policy()

    def _restore_detail_panel_width(self) -> None:
        self.detail_panel.setFixedWidth(self.detail_panel_width())

    def _freeze_icon_panel_width(self) -> None:
        if self._icon_panel_width_lock is not None:
            return
        list_width = max(1, self.list_widget.width())
        panel_width = max(1, self.main_panel.width())
        self._icon_panel_width_lock = (
            self.list_widget.minimumWidth(),
            self.list_widget.maximumWidth(),
            self.main_panel.minimumWidth(),
            self.main_panel.maximumWidth(),
        )
        self.list_widget.setMinimumWidth(list_width)
        self.list_widget.setMaximumWidth(list_width)
        self.main_panel.setMinimumWidth(panel_width)
        self.main_panel.setMaximumWidth(panel_width)
        index = self.root_layout.indexOf(self.main_panel)
        if index >= 0:
            item = self.root_layout.itemAt(index)
            if item is not None:
                self._icon_panel_alignment_lock = item.alignment()
                self.root_layout.setAlignment(
                    self.main_panel,
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                )

    def _unfreeze_icon_panel_width(self) -> None:
        locked_width = self._icon_panel_width_lock
        if locked_width is None:
            return
        self._icon_panel_width_lock = None
        list_minimum_width, list_maximum_width, panel_minimum_width, panel_maximum_width = locked_width
        self.list_widget.setMinimumWidth(list_minimum_width)
        self.list_widget.setMaximumWidth(list_maximum_width)
        self.main_panel.setMinimumWidth(panel_minimum_width)
        self.main_panel.setMaximumWidth(panel_maximum_width)
        alignment = self._icon_panel_alignment_lock
        self._icon_panel_alignment_lock = None
        if alignment is not None:
            self.root_layout.setAlignment(self.main_panel, alignment)

    def _stop_mode_reveal_animation(self) -> None:
        animation = self._mode_reveal_animation
        if animation is not None:
            animation.stop()
            animation.deleteLater()
        widget = self._mode_reveal_widget
        if widget is not None:
            effect = widget.graphicsEffect()
            if isinstance(effect, QGraphicsOpacityEffect):
                effect.setOpacity(1.0)
                widget.setGraphicsEffect(None)
        self._mode_reveal_animation = None
        self._mode_reveal_widget = None

    def _fade_in_mode_widget(self, widget: QWidget) -> None:
        self._stop_mode_reveal_animation()
        widget.setVisible(True)
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(MODE_REVEAL_ANIMATION_MS)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)

        def finish_reveal() -> None:
            if self._mode_reveal_animation is not animation:
                return
            effect.setOpacity(1.0)
            widget.setGraphicsEffect(None)
            animation.deleteLater()
            self._mode_reveal_animation = None
            self._mode_reveal_widget = None

        animation.finished.connect(finish_reveal)
        self._mode_reveal_animation = animation
        self._mode_reveal_widget = widget
        animation.start()

    def _finish_window_resize_animation(self) -> None:
        target_visible = self._resize_animation_target_detail_visible
        self._resize_animation_target_detail_visible = None
        animation_group = self._detail_mode_animation_group
        self._detail_mode_animation_group = None
        self._resize_animation = None
        self._detail_panel_width_animation = None
        if target_visible is None:
            if animation_group is not None:
                animation_group.deleteLater()
            self._unfreeze_icon_panel_width()
            return
        self._restore_detail_panel_width()
        self.detail_panel.setVisible(target_visible)
        self.compact_action_bar.setVisible(not target_visible)
        self._unfreeze_icon_panel_width()
        self.root_widget.update()
        self._fade_in_mode_widget(self.detail_panel if target_visible else self.compact_action_bar)
        if animation_group is not None:
            animation_group.deleteLater()

    def _stop_window_resize_animation(
        self,
        restore_detail_width: bool = True,
        restore_icon_panel_width: bool = True,
    ) -> None:
        self._stop_mode_reveal_animation()
        animation_group = self._detail_mode_animation_group
        if animation_group is not None:
            animation_group.stop()
            animation_group.deleteLater()
            self._detail_mode_animation_group = None
        else:
            animation = self._resize_animation
            if animation is not None:
                animation.stop()
            detail_animation = self._detail_panel_width_animation
            if detail_animation is not None:
                detail_animation.stop()
        self._resize_animation = None
        self._detail_panel_width_animation = None
        self._resize_animation_target_detail_visible = None
        if restore_detail_width:
            self._restore_detail_panel_width()
        if restore_icon_panel_width:
            self._unfreeze_icon_panel_width()

    def _detail_panel_animation_start_width(self, target_visible: bool) -> int:
        detail_width = self.detail_panel_width()
        detail_animation = self._detail_panel_width_animation
        if detail_animation is not None and detail_animation.state() == QPropertyAnimation.State.Running:
            return max(0, min(detail_width, self.detail_panel.maximumWidth()))
        if target_visible and not self.detail_panel.isVisible():
            return 0
        return max(0, min(detail_width, self.detail_panel.width()))

    def _animate_detail_panel_width(self, target_visible: bool) -> None:
        detail_width = self.detail_panel_width()
        start_width = self._detail_panel_animation_start_width(target_visible)
        end_width = detail_width if target_visible else 0
        self.detail_panel.setVisible(True)
        self.detail_panel.setMinimumWidth(0)
        self.detail_panel.setMaximumWidth(start_width)

        animation = QPropertyAnimation(self.detail_panel, b"maximumWidth")
        animation.setDuration(DETAIL_MODE_ANIMATION_MS)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.setStartValue(start_width)
        animation.setEndValue(end_width)
        self._detail_panel_width_animation = animation

    def _animate_window_resize(
        self,
        target_size: QSize,
        detail_visible: bool | None = None,
        animate_detail_panel: bool = False,
    ) -> None:
        if target_size == self.size():
            if detail_visible is None:
                self._stop_window_resize_animation()
            elif not animate_detail_panel:
                self._stop_window_resize_animation()
                self._resize_animation_target_detail_visible = detail_visible
                self._finish_window_resize_animation()
            else:
                self._stop_window_resize_animation(restore_detail_width=False, restore_icon_panel_width=False)
                self._freeze_icon_panel_width()
                self._resize_animation_target_detail_visible = detail_visible
                animation_group = QParallelAnimationGroup(self)
                animation_group.finished.connect(self._finish_window_resize_animation)
                self._animate_detail_panel_width(detail_visible)
                if self._detail_panel_width_animation is not None:
                    animation_group.addAnimation(self._detail_panel_width_animation)
                self._detail_mode_animation_group = animation_group
                animation_group.start()
            return
        self._stop_window_resize_animation(restore_detail_width=False, restore_icon_panel_width=False)
        self._freeze_icon_panel_width()
        self._resize_animation_target_detail_visible = detail_visible
        animation_group = QParallelAnimationGroup(self)
        animation_group.finished.connect(self._finish_window_resize_animation)
        animation = QPropertyAnimation(self, b"size")
        animation.setStartValue(self.size())
        animation.setEndValue(target_size)
        animation.setDuration(DETAIL_MODE_ANIMATION_MS)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation_group.addAnimation(animation)
        self._resize_animation = animation
        if detail_visible is not None and animate_detail_panel:
            self._animate_detail_panel_width(detail_visible)
            if self._detail_panel_width_animation is not None:
                animation_group.addAnimation(self._detail_panel_width_animation)
        self._detail_mode_animation_group = animation_group
        animation_group.start()

    def resize_for_detail_panel(
        self,
        visible: bool,
        base_width: int | None = None,
        animate: bool = False,
        animate_detail_panel: bool = False,
        reveal_detail_panel_after_animation: bool = False,
    ) -> None:
        self.update_window_minimum_for_detail_state()
        if self.fixed_size_skin_active():
            return
        if self.isMaximized() or self.isFullScreen():
            return

        delta = self.detail_panel_delta_width()
        width = self.width() if base_width is None else base_width
        animation = self._resize_animation
        if animation is not None and animation.state() == QPropertyAnimation.State.Running:
            # Mid-animation toggle: base the new target on where the previous
            # animation was heading, not the transient current width.
            end_value = animation.endValue()
            if isinstance(end_value, QSize):
                width = end_value.width()
        target_width = width + delta if visible else width - delta
        target_width = max(self.minimumWidth(), target_width)
        screen = self.screen()
        if screen is not None:
            target_width = min(target_width, screen.availableGeometry().width())
        target_size = QSize(target_width, self.height())
        if animate and self.isVisible():
            detail_visible = visible if (animate_detail_panel or reveal_detail_panel_after_animation) else None
            self._animate_window_resize(target_size, detail_visible, animate_detail_panel=animate_detail_panel)
        else:
            self._stop_window_resize_animation()
            self.resize(target_size)

    def apply_detail_panel_visibility(
        self,
        save: bool = False,
        show_status: bool = False,
        resize_window: bool = False,
        animate: bool = False,
    ) -> None:
        visible = bool(self.skin.detail_panel_visible)
        if self.icon_only:
            self.detail_panel.setVisible(False)
            self.compact_action_bar.setVisible(False)
            self.detail_toggle_button.blockSignals(True)
            self.detail_toggle_button.setChecked(visible)
            self.detail_toggle_button.setText(self.t("mode_advanced") if visible else self.t("mode_easy"))
            self.detail_toggle_button.blockSignals(False)
            self.update_toolbar_mode_style(visible)
            if save:
                self.save_skin_settings()
            return

        base_width = self.width()
        animated_resize = bool(
            resize_window
            and animate
            and self.isVisible()
            and not self.fixed_size_skin_active()
            and not self.isMaximized()
            and not self.isFullScreen()
        )
        if animated_resize:
            self.detail_panel.setVisible(False)
            self.compact_action_bar.setVisible(False)
        else:
            self._stop_window_resize_animation()
            self.detail_panel.setVisible(visible)
            self.compact_action_bar.setVisible(not visible)
        self.detail_toggle_button.blockSignals(True)
        self.detail_toggle_button.setChecked(visible)
        self.detail_toggle_button.setText(self.t("mode_advanced") if visible else self.t("mode_easy"))
        self.detail_toggle_button.blockSignals(False)
        self.update_toolbar_mode_style(visible)
        if resize_window:
            self.resize_for_detail_panel(
                visible,
                base_width,
                animate=animate,
                reveal_detail_panel_after_animation=animated_resize,
            )
        else:
            self.update_window_minimum_for_detail_state()
        self.root_widget.update()
        if save:
            self.save_skin_settings()
        if show_status:
            key = "status_detail_panel_shown" if visible else "status_detail_panel_hidden"
            self.statusBar().showMessage(self.t(key))

    def toggle_detail_panel(self, checked: bool) -> None:
        previous = SkinSettings(**asdict(self.skin))
        self.skin.detail_panel_visible = bool(checked)
        self.apply_detail_panel_visibility(save=False, show_status=False, resize_window=True, animate=True)
        if not self.save_skin_settings():
            self.skin = previous
            self.apply_detail_panel_visibility(save=False, show_status=False, resize_window=True, animate=False)
            return
        key = "status_detail_panel_shown" if self.skin.detail_panel_visible else "status_detail_panel_hidden"
        self.statusBar().showMessage(self.t(key))

    def apply_icon_only_mode(
        self,
        active: bool,
        save: bool = False,
        show_status: bool = False,
        resize_window: bool = True,
    ) -> None:
        active = bool(active)
        previous = SkinSettings(**asdict(self.skin)) if save else None
        previous_pre_icon_only_size = self.pre_icon_only_size
        # Stop any in-flight Easy/Advanced mode transition first. Otherwise its
        # finish callback could re-show the detail panel while icon-only mode
        # is active and leave the icon panel width/alignment locks applied.
        self._stop_window_resize_animation()
        was_active = self.icon_only
        if active and not was_active:
            self.pre_icon_only_size = self.size()
        self.icon_only = active
        self.skin.icon_only = active

        self.icon_only_action.blockSignals(True)
        self.icon_only_action.setChecked(active)
        self.icon_only_action.blockSignals(False)

        self.icon_only_restore_button.setVisible(active)
        self.side_toolbar.setVisible(not active)
        self.list_widget.setAcceptDrops(not active)
        self.list_widget.viewport().setAcceptDrops(not active)
        self.list_widget.set_drag_highlight_active(False)

        if active:
            self.detail_panel.setVisible(False)
            self.compact_action_bar.setVisible(False)
            self.statusBar().setVisible(False)
            if self.fixed_size_skin_active():
                self.apply_window_resize_policy()
            else:
                self.statusBar().setSizeGripEnabled(False)
                self.setMaximumSize(16777215, 16777215)
                toolbar_width = self.side_toolbar.width() or self.side_toolbar.minimumWidth()
                target_min_width = max(520, self.collapsed_min_width - toolbar_width - self.body_row.spacing())
                self.setMinimumSize(target_min_width, self.minimum_window_height)
                if resize_window and not self.isMaximized() and not self.isFullScreen():
                    easy_size = self.fixed_window_size_for_detail_state(False)
                    target_width = max(target_min_width, easy_size.width() - toolbar_width - self.body_row.spacing())
                    screen = self.screen()
                    if screen is not None:
                        target_width = min(target_width, screen.availableGeometry().width())
                    self.resize(target_width, max(self.height(), self.minimum_window_height))
            self.refresh_list()
        else:
            restore_size = self.pre_icon_only_size
            self.pre_icon_only_size = None
            self.side_toolbar.setVisible(True)
            self.statusBar().setVisible(True)
            self.apply_detail_panel_visibility(save=False, show_status=False, resize_window=resize_window and restore_size is None)
            if (
                resize_window
                and restore_size is not None
                and not self.fixed_size_skin_active()
                and not self.isMaximized()
                and not self.isFullScreen()
            ):
                self.resize(
                    max(self.minimumWidth(), restore_size.width()),
                    max(self.minimumHeight(), restore_size.height()),
                )
            self.refresh_list()

        self.root_widget.update()
        if save and not self.save_skin_settings():
            assert previous is not None
            self.skin = previous
            self.apply_icon_only_mode(previous.icon_only, save=False, show_status=False, resize_window=resize_window)
            self.pre_icon_only_size = previous_pre_icon_only_size
            return
        if show_status:
            key = "status_icon_only_on" if active else "status_icon_only_off"
            self.statusBar().showMessage(self.t(key))

    def set_language(self, language: str) -> None:
        if language not in SUPPORTED_LANGUAGES:
            return
        if self.skin.language == language:
            self.retranslate_ui(update_status=False)
            return
        previous = SkinSettings(**asdict(self.skin))
        self.skin.language = language
        if not self.save_skin_settings():
            self.skin = previous
            self.retranslate_ui(update_status=False)
            return
        self.retranslate_ui(update_status=False)
        self.refresh_categories()
        self.refresh_list()
        self.statusBar().showMessage(self.t("status_language", language_name=SUPPORTED_LANGUAGES[language]))

    def icon_size_index(self) -> int:
        icon_size = nearest_icon_size(self.skin.icon_size)
        try:
            return ICON_SIZE_STEPS.index(icon_size)
        except ValueError:
            return ICON_SIZE_STEPS.index(DEFAULT_ICON_SIZE)

    def icon_grid_size_for_current_skin(self, icon_size: int) -> QSize:
        ui = skin_ui_patch(self.skin)
        base_width = int_patch_value(ui, "icon_grid_width", 88, 64, 180)
        base_height = int_patch_value(ui, "icon_grid_height", 78, 64, 180)
        padding_width = max(24, base_width - DEFAULT_ICON_SIZE)
        padding_height = max(22, base_height - DEFAULT_ICON_SIZE)
        return QSize(icon_size + padding_width, icon_size + padding_height)

    def apply_icon_size(self, update_items: bool = False, save: bool = False, show_status: bool = False) -> None:
        icon_size = nearest_icon_size(self.skin.icon_size)
        self.skin.icon_size = icon_size
        grid_size = self.icon_grid_size_for_current_skin(icon_size)
        self.list_widget.setIconSize(QSize(icon_size, icon_size))
        self.list_widget.setGridSize(grid_size)

        index = self.icon_size_index()
        self.icon_size_decrease_button.setEnabled(index > 0)
        self.icon_size_increase_button.setEnabled(index < len(ICON_SIZE_STEPS) - 1)

        if update_items:
            self.refresh_list()
        if save:
            self.save_skin_settings()
        if show_status:
            self.statusBar().showMessage(self.t("status_icon_size", size=icon_size))
        else:
            self.refresh_status_display()

    def adjust_icon_size(self, direction: int) -> None:
        current_index = self.icon_size_index()
        next_index = max(0, min(len(ICON_SIZE_STEPS) - 1, current_index + direction))
        if next_index == current_index:
            self.apply_icon_size()
            return
        previous = SkinSettings(**asdict(self.skin))
        self.skin.icon_size = ICON_SIZE_STEPS[next_index]
        self.apply_icon_size(update_items=True, save=False, show_status=False)
        if not self.save_skin_settings():
            self.skin = previous
            self.apply_icon_size(update_items=True, save=False, show_status=False)
            return
        self.statusBar().showMessage(self.t("status_icon_size", size=self.skin.icon_size))

    def open_skin_dialog(self) -> None:
        dialog = SkinDialog(self.skin, self.skin.language, self)
        candidate: SkinSettings | None = None
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                candidate = dialog.to_settings()
        finally:
            dialog.deleteLater()
        if candidate is None:
            return
        if self.should_confirm_fixed_size_skin(candidate) and not self.confirm_fixed_size_skin(candidate):
            return
        previous = self.skin
        self.skin = candidate
        if not self.save_skin_settings():
            self.skin = previous
            return
        self.apply_skin()
        self.refresh_list()
        self.retranslate_ui(update_status=False)
        self.statusBar().showMessage(self.t("status_skin_saved"))

    def apply_skin(self) -> None:
        app = QApplication.instance()
        if app is not None:
            apply_style(app, self.skin)
        self.clear_visual_caches()
        self.root_widget.set_skin(self.skin)
        self.apply_skin_patch_ui()

    def apply_skin_patch_ui(self) -> None:
        ui = skin_ui_patch(self.skin)
        detail_width = int_patch_value(ui, "detail_panel_width", 370, 280, 520)
        root_margin = int_patch_value(ui, "root_margin", 16, 0, 64)
        panel_spacing = int_patch_value(ui, "panel_spacing", 14, 0, 48)
        main_spacing = int_patch_value(ui, "main_panel_spacing", 12, 0, 32)
        button_height = int_patch_value(ui, "button_min_height", 40, 28, 60)
        toolbar_height = int_patch_value(ui, "toolbar_button_min_height", 42, 34, 64)
        detail_field_height = int_patch_value(ui, "detail_field_min_height", 42, 32, 66)
        title_bar_height = int_patch_value(ui, "title_bar_height", 46, 38, 76)

        self.title_bar.setFixedHeight(title_bar_height)
        self.title_bar_layout.setContentsMargins(root_margin, 6, root_margin, 0)
        self.root_widget.set_content_top_offset(title_bar_height)
        self.root_layout.setContentsMargins(root_margin, root_margin, root_margin, root_margin)
        self.root_layout.setSpacing(panel_spacing)
        self.main_layout.setSpacing(main_spacing)
        self.body_row.setSpacing(main_spacing)
        self.side_toolbar_layout.setSpacing(max(6, min(12, main_spacing)))
        self.detail_panel.setFixedWidth(detail_width)
        self.apply_icon_size()
        self.apply_window_corner_mask()
        for control in [
            self.name_edit,
            self.path_edit,
            self.category_edit,
        ]:
            control.setMinimumHeight(detail_field_height)
        for button in self.browse_buttons:
            button.setFixedSize(QSize(max(42, detail_field_height), detail_field_height))
        detail_action_buttons = [
            self.save_button,
            self.run_button,
            self.remove_button,
            self.location_button,
        ]
        compact_action_buttons = [
            self.compact_save_button,
            self.compact_run_button,
            self.compact_remove_button,
            self.compact_location_button,
        ]
        for button in detail_action_buttons:
            button.setMinimumHeight(button_height)
        compact_size = max(button_height + 10, 56)
        for button in compact_action_buttons:
            button.setFixedSize(QSize(compact_size, compact_size))
        self.compact_status_panel.setMinimumHeight(compact_size)
        self.compact_status_panel.setMaximumHeight(compact_size)
        self.detail_status_panel.setMinimumHeight(max(52, button_height + 12))
        self.detail_status_panel.setMaximumHeight(max(62, button_height + 18))
        toolbar_button_size = max(44, min(54, toolbar_height + 6))
        self.side_toolbar.setFixedWidth(toolbar_button_size)
        for button in [
            self.search_button,
            self.category_button,
            self.steam_import_button,
            self.detail_toggle_button,
            self.skin_button,
            self.edit_button,
            self.icon_size_decrease_button,
            self.icon_size_increase_button,
        ]:
            button.setFixedSize(QSize(toolbar_button_size, toolbar_button_size))
        close_size = max(32, min(48, toolbar_height))
        self.close_button.setFixedSize(QSize(close_size, close_size))
        self.icon_only_restore_button.setFixedSize(QSize(close_size, close_size))
        self.update_toolbar_mode_style(bool(self.skin.detail_panel_visible))
        self.search_edit.setMinimumHeight(toolbar_height)
        self.category_filter.setMinimumHeight(toolbar_height)
        self.apply_filter_button_visuals()
        self.apply_icon_size_button_visuals()
        self.apply_edit_menu_action_icons()
        self.update_window_minimum_for_detail_state()
        self.apply_detail_button_visuals()
        self.apply_compact_button_visuals()
        self.update_remove_controls(self.store.get(self.selected_id))
        if self.icon_only:
            self.apply_icon_only_mode(True, save=False, show_status=False, resize_window=False)

    def toggle_startup(self, checked: bool) -> None:
        try:
            set_startup_enabled(checked)
            self.startup_action.setChecked(is_startup_enabled())
            state = self.t("state_enabled") if checked else self.t("state_disabled")
            self.statusBar().showMessage(self.t("status_startup", state=state))
        except Exception as exc:
            self.startup_action.setChecked(is_startup_enabled())
            QMessageBox.warning(
                self,
                self.t("startup_error_title"),
                self.t("startup_error_message", error=exc),
            )

    def schedule_refresh_list(self) -> None:
        self.refresh_timer.start()

    def runtime_state_for_item(self, item: LauncherItem | None) -> ItemProcessState:
        if item is None:
            return ItemProcessState()
        return self.process_states.get(item.id, ItemProcessState())

    def launch_cooldown_active(self, item: LauncherItem) -> bool:
        target_key = item_launch_target_key(item)
        deadline = self.launch_cooldowns.get(target_key, 0.0)
        if deadline <= time.monotonic():
            self.launch_cooldowns.pop(target_key, None)
            return False
        return True

    def launch_check_pending(self, item: LauncherItem) -> bool:
        pending = self.pending_launch_checks.get(item.id)
        return (
            pending is not None
            and pending.fingerprint == item_process_fingerprint(item)
        )

    def launch_target_check_pending(self, item: LauncherItem) -> bool:
        target_key = item_launch_target_key(item)
        return any(pending.target_key == target_key for pending in self.pending_launch_checks.values())

    def item_launch_blocked(self, item: LauncherItem, state: ItemProcessState | None = None) -> bool:
        if item.allow_multiple_instances:
            return False
        current_state = state or self.runtime_state_for_item(item)
        return (
            current_state.running
            or self.launch_target_check_pending(item)
            or self.launch_cooldown_active(item)
        )

    def item_tooltip_parts(self, item: LauncherItem, state: ItemProcessState) -> list[str]:
        parts = [item.name]
        if state.running:
            parts.append(self.t("running_badge_hint", count=len(state.identities)))
        elif not item.allow_multiple_instances and (
            self.launch_target_check_pending(item) or self.launch_cooldown_active(item)
        ):
            parts.append(self.t("launch_checking"))
        if item.favorite:
            parts.append(self.t("favorite"))
        parts.extend([item.category, item.path])
        if not self.icon_only:
            parts.append(self.t("favorite_badge_hint"))
        return [part for part in parts if part]

    def update_visible_item_runtime(self, item: LauncherItem) -> None:
        list_item = self.list_items_by_id.get(item.id)
        if list_item is None:
            return
        state = self.runtime_state_for_item(item)
        running = state.running
        list_item.setData(RUNNING_ROLE, running)
        list_item.setData(LAUNCH_BLOCKED_ROLE, self.item_launch_blocked(item, state))
        accessible_text = item.name
        if running:
            accessible_text = f"{item.name}, {self.t('running_badge_hint', count=len(state.identities))}"
        elif not item.allow_multiple_instances and (
            self.launch_target_check_pending(item) or self.launch_cooldown_active(item)
        ):
            accessible_text = f"{item.name}, {self.t('launch_checking')}"
        list_item.setData(Qt.ItemDataRole.AccessibleTextRole, accessible_text)
        list_item.setToolTip("\n".join(self.item_tooltip_parts(item, state)))
        list_item.setStatusTip(
            self.t("running_badge_hint", count=len(state.identities))
            if running
            else ("" if self.icon_only else self.t("favorite_badge_hint"))
        )
        visual_rect = self.list_widget.visualItemRect(list_item)
        if not visual_rect.isNull():
            self.list_widget.viewport().update(visual_rect)

    def update_runtime_process_states(
        self,
        scanned_states: dict[str, ItemProcessState] | None = None,
        scanned_fingerprints: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        previous_states = self.process_states
        if scanned_states is None:
            snapshot = (
                self.process_snapshot
                if isinstance(self.process_snapshot, ProcessSnapshotIndex)
                else ProcessSnapshotIndex.build(self.process_snapshot)
            )
            next_states = {
                item.id: item_process_state(item, snapshot)
                for item in self.store.items
            }
        else:
            fingerprints = scanned_fingerprints or {}
            next_states = {
                item.id: (
                    scanned_states.get(item.id, ItemProcessState())
                    if fingerprints.get(item.id) == item_process_fingerprint(item)
                    else ItemProcessState()
                )
                for item in self.store.items
            }
        changed_ids = {
            item_id
            for item_id, state in next_states.items()
            if previous_states.get(item_id, ItemProcessState()) != state
        }
        changed_ids.update(item_id for item_id in previous_states if item_id not in next_states)
        self.process_states = next_states
        now = time.monotonic()
        for item in self.store.items:
            target_key = item_launch_target_key(item)
            if next_states[item.id].running and target_key in self.launch_cooldowns:
                self.launch_cooldowns.pop(target_key, None)
                changed_ids.add(item.id)
        expired_targets = {
            target_key
            for target_key, deadline in self.launch_cooldowns.items()
            if deadline <= now
        }
        for target_key in expired_targets:
            self.launch_cooldowns.pop(target_key, None)
            changed_ids.update(
                item.id
                for item in self.store.items
                if item_launch_target_key(item) == target_key
            )

        for item_id, pending in list(self.pending_closes.items()):
            remaining = tuple(
                identity
                for identity in pending.identities
                if identity_in_snapshot(identity, self.process_snapshot)
            )
            item = self.store.get(item_id)
            if not remaining:
                self.pending_closes.pop(item_id, None)
                changed_ids.add(item_id)
                if item is not None:
                    self.statusBar().showMessage(self.t("status_terminated", name=item.name))
            elif now >= pending.deadline:
                self.pending_closes.pop(item_id, None)
                changed_ids.add(item_id)
                if item is not None:
                    self.statusBar().showMessage(self.t("status_terminate_pending", name=item.name))
            elif remaining != pending.identities:
                self.pending_closes[item_id] = PendingClose(remaining, pending.deadline)
                changed_ids.add(item_id)

        for item_id in changed_ids:
            item = self.store.get(item_id)
            if item is not None:
                self.update_visible_item_runtime(item)
        if self.selected_id in changed_ids:
            self.update_launch_controls(self.store.get(self.selected_id))

    def update_launch_controls(self, item: LauncherItem | None) -> None:
        enabled = item is not None and item.id not in self.pending_closes
        if item is not None:
            state = self.runtime_state_for_item(item)
            if not state.running and self.item_launch_blocked(item, state):
                enabled = False
        for button in [self.run_button, self.compact_run_button]:
            button.setEnabled(enabled)
        self.apply_detail_button_visuals()
        self.apply_compact_button_visuals()

    def prune_item_caches(self) -> None:
        item_ids = {item.id for item in self.store.items}
        stale_ids = [item_id for item_id in self.search_text_cache if item_id not in item_ids]
        for item_id in stale_ids:
            self.search_text_cache.pop(item_id, None)

    def cached_item_search_text(self, item: LauncherItem) -> str:
        fingerprint = (item.name, item.path, item.shortcut_path, item.category)
        cached = self.search_text_cache.get(item.id)
        if cached is not None and cached[0] == fingerprint:
            return cached[1]

        search_text = " ".join(fingerprint).lower()
        self.search_text_cache[item.id] = (fingerprint, search_text)
        return search_text

    def clear_visual_caches(self) -> None:
        self.fallback_icon_cache.clear()
        self.generated_button_icon_cache.clear()

    def add_grid_item_icon(self) -> QIcon:
        icon_size = max(32, self.list_widget.iconSize().height())
        generated = self._generated_button_icon("add_grid_item", icon_size)
        if generated is None:
            return self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogNewFolder)
        return generated[0]

    def create_add_list_item(self) -> QListWidgetItem:
        list_item = QListWidgetItem(self.add_grid_item_icon(), "")
        list_item.setData(Qt.ItemDataRole.UserRole, None)
        list_item.setData(ADD_ACTION_ROLE, True)
        list_item.setData(FAVORITE_ROLE, False)
        list_item.setData(STEAM_ROLE, False)
        list_item.setData(RUNNING_ROLE, False)
        list_item.setData(LAUNCH_BLOCKED_ROLE, False)
        list_item.setData(Qt.ItemDataRole.AccessibleTextRole, self.t("add_program"))
        list_item.setSizeHint(self.list_widget.gridSize())
        list_item.setToolTip(self.t("add_program"))
        list_item.setStatusTip(self.t("add_program"))
        list_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        return list_item

    def refresh_categories(self) -> None:
        current_filter_data = self.category_filter.currentData()
        current_filter_text = self.category_filter.currentText()
        current_edit = self.category_edit.currentText()
        categories = self.store.categories()

        self.category_filter.blockSignals(True)
        self.category_filter.clear()
        self.category_filter.addItem(self.t("filter_all"), "__all__")
        self.category_filter.addItem(self.t("filter_favorites"), "__favorites__")
        for category in categories:
            self.category_filter.addItem(category, category)
        index = self.category_filter.findData(current_filter_data)
        if index < 0:
            index = self.category_filter.findText(current_filter_text)
        self.category_filter.setCurrentIndex(index if index >= 0 else 0)
        self.category_filter.blockSignals(False)
        self.rebuild_category_menu()
        self.update_category_button_state()

        self.category_edit.clear()
        self.category_edit.addItems(categories)
        if current_edit:
            self.category_edit.setCurrentText(current_edit)

    def refresh_list(self) -> None:
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()

        query = self.search_edit.text().strip().lower()
        category = self.category_filter.currentData()
        selected_id = self.selected_id

        self.prune_item_caches()
        self.list_widget.clear()
        self.list_items_by_id.clear()
        if not self.icon_only:
            self.list_widget.addItem(self.create_add_list_item())
        filtered = []
        for item in self.store.items:
            haystack = self.cached_item_search_text(item)
            if query and query not in haystack:
                continue
            if category == "__favorites__" and not item.favorite:
                continue
            if category not in ("", None, "__all__", "__favorites__") and item.category != category:
                continue
            filtered.append(item)

        filtered.sort(key=lambda item: (not item.favorite, item.category.lower(), item.name.lower()))
        icon_cell_size = self.list_widget.gridSize()
        for item in filtered:
            state = self.runtime_state_for_item(item)
            list_item = QListWidgetItem(self.icon_for_item(item), "")
            list_item.setData(Qt.ItemDataRole.UserRole, item.id)
            list_item.setData(FAVORITE_ROLE, item.favorite)
            list_item.setData(STEAM_ROLE, is_steam_item(item))
            list_item.setData(RUNNING_ROLE, state.running)
            list_item.setData(LAUNCH_BLOCKED_ROLE, self.item_launch_blocked(item, state))
            accessible_text = item.name
            if state.running:
                accessible_text = f"{item.name}, {self.t('running_badge_hint', count=len(state.identities))}"
            elif not item.allow_multiple_instances and (
                self.launch_target_check_pending(item) or self.launch_cooldown_active(item)
            ):
                accessible_text = f"{item.name}, {self.t('launch_checking')}"
            list_item.setData(Qt.ItemDataRole.AccessibleTextRole, accessible_text)
            list_item.setSizeHint(icon_cell_size)
            list_item.setToolTip("\n".join(self.item_tooltip_parts(item, state)))
            list_item.setStatusTip(
                self.t("running_badge_hint", count=len(state.identities))
                if state.running
                else ("" if self.icon_only else self.t("favorite_badge_hint"))
            )
            self.list_widget.addItem(list_item)
            self.list_items_by_id[item.id] = list_item
            if item.id == selected_id:
                list_item.setSelected(True)
                self.list_widget.setCurrentItem(list_item)

        self.list_widget.setToolTip("")

        if selected_id and not self.store.get(selected_id):
            self.selected_id = None
            self.clear_detail()

        self.statusBar().showMessage(self.t("status_showing", shown=len(filtered), total=len(self.store.items)))
        self.refresh_status_display()

    def icon_for_item(self, item: LauncherItem) -> QIcon:
        for candidate in [item.icon_path, item.shortcut_path, item.path]:
            candidate = normalize_icon_location(candidate)
            if not candidate or not Path(candidate).exists():
                continue

            candidate_path = Path(candidate)
            try:
                stat = candidate_path.stat()
            except OSError:
                continue

            cache_key = (str(candidate_path), int(stat.st_mtime_ns), int(stat.st_size))
            icon = self.icon_cache.get(cache_key)
            if icon is None:
                if candidate_path.suffix.lower() in {".ico", ".png", ".jpg", ".jpeg", ".bmp", ".webp"}:
                    icon = QIcon(candidate)
                else:
                    icon = self.icon_provider.icon(QFileInfo(candidate))
                if not icon.isNull():
                    store_capped_cache(self.icon_cache, cache_key, icon, ICON_CACHE_LIMIT)
            if not icon.isNull():
                return icon

        return self.fallback_icon(item.name)

    def fallback_icon(self, name: str) -> QIcon:
        palette = self.skin.palette()
        ui = skin_ui_patch(self.skin)
        icon_bg = str(ui.get("fallback_icon_bg") or palette["button"])
        icon_border = str(ui.get("fallback_icon_border") or palette["accent"])
        icon_text = str(ui.get("fallback_icon_text") or palette["text"])
        icon_style = str(ui.get("fallback_icon_style") or "classic").lower()
        letter = (name.strip()[:1] or "?").upper()
        cache_key = (letter, icon_bg, icon_border, icon_text, icon_style)
        cached = self.fallback_icon_cache.get(cache_key)
        if cached is not None:
            return cached

        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(qcolor(icon_bg))
        painter.setPen(qcolor(icon_border))
        painter.drawRoundedRect(2, 2, 44, 44, 8, 8)
        if icon_style == "rune":
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(24, 7, 39, 24)
            painter.drawLine(39, 24, 24, 41)
            painter.drawLine(24, 41, 9, 24)
            painter.drawLine(9, 24, 24, 7)
        elif icon_style == "mecha":
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(9, 12, 39, 12)
            painter.drawLine(39, 12, 39, 36)
            painter.drawLine(39, 36, 9, 36)
            painter.drawLine(9, 36, 9, 12)
            painter.drawLine(12, 9, 22, 9)
            painter.drawLine(26, 39, 36, 39)
            painter.drawLine(7, 24, 13, 24)
            painter.drawLine(35, 24, 41, 24)
        painter.setPen(qcolor(icon_text))
        painter.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, letter)
        painter.end()
        icon = QIcon(pixmap)
        store_capped_cache(self.fallback_icon_cache, cache_key, icon, FALLBACK_ICON_CACHE_LIMIT)
        return icon

    def on_selection_changed(self, current: QListWidgetItem | None, previous: QListWidgetItem | None) -> None:
        del previous
        if current is not None and current.data(ADD_ACTION_ROLE):
            self.refresh_status_display()
            return

        if current is None:
            self.selected_id = None
            self.clear_detail()
            self.set_detail_enabled(False)
            self.path_manually_edited = False
            self.refresh_status_display()
            return

        self.selected_id = current.data(Qt.ItemDataRole.UserRole)
        item = self.store.get(self.selected_id)
        if not item:
            self.clear_detail()
            self.set_detail_enabled(False)
            self.path_manually_edited = False
            self.refresh_status_display()
            return

        self.name_edit.setText(item.name)
        self.path_edit.setText(item.path)
        self.shortcut_path_edit.setText(item.shortcut_path)
        self.arguments_edit.setText(item.arguments)
        self.working_dir_edit.setText(item.working_dir)
        self.icon_path_edit.setText(item.icon_path)
        self.category_edit.setCurrentText(item.category)
        self.favorite_check.setChecked(item.favorite)
        self.allow_multiple_check.setChecked(item.allow_multiple_instances)
        self.path_manually_edited = False
        self.set_detail_enabled(True)
        self.update_launch_controls(item)
        self.update_location_controls(item)
        self.statusBar().showMessage(self.t("status_selected", name=item.name))

    def on_list_item_double_clicked(self, list_item: QListWidgetItem) -> None:
        if list_item.data(ADD_ACTION_ROLE):
            return
        self.launch_selected()

    def clear_detail(self) -> None:
        for edit in [
            self.name_edit,
            self.path_edit,
            self.shortcut_path_edit,
            self.arguments_edit,
            self.working_dir_edit,
            self.icon_path_edit,
        ]:
            edit.clear()
        self.category_edit.setCurrentText("General")
        self.favorite_check.setChecked(False)
        self.allow_multiple_check.setChecked(False)
        self.path_manually_edited = False

    def set_detail_enabled(self, enabled: bool) -> None:
        controls = [
            self.name_edit,
            self.path_edit,
            self.shortcut_path_edit,
            self.arguments_edit,
            self.working_dir_edit,
            self.icon_path_edit,
            self.category_edit,
            self.favorite_check,
            self.allow_multiple_check,
            self.save_button,
            self.run_button,
            self.remove_button,
            self.location_button,
            self.compact_save_button,
            self.compact_run_button,
            self.compact_remove_button,
            self.compact_location_button,
        ]
        for control in controls:
            control.setEnabled(enabled)
        self.update_launch_controls(self.store.get(self.selected_id) if enabled else None)
        self.update_remove_controls(self.store.get(self.selected_id) if enabled else None)
        if not enabled:
            self.update_location_controls(None)

    def can_remove_item(self, item: LauncherItem | None) -> bool:
        return item is not None and not item.favorite

    def update_remove_controls(self, item: LauncherItem | None) -> None:
        enabled = self.can_remove_item(item)
        if item is not None and item.favorite:
            tooltip = self.t("remove_favorite_disabled")
        else:
            tooltip = self.t("remove")

        for button in [self.remove_button, self.compact_remove_button]:
            button.setEnabled(enabled)
            button.setToolTip(tooltip)
            button.setStatusTip(tooltip)
            button.setAccessibleName(tooltip)
        self.remove_action.setEnabled(enabled)
        self.remove_action.setToolTip(tooltip)
        self.remove_action.setStatusTip(tooltip)

    def can_open_item_location(self, item: LauncherItem | None) -> bool:
        if item is None:
            return False
        target = (item.shortcut_path or item.path).strip()
        if not target or is_uri(target):
            return False
        return Path(target).exists()

    def update_location_controls(self, item: LauncherItem | None) -> None:
        enabled = self.can_open_item_location(item)
        self.location_button.setEnabled(enabled)
        self.compact_location_button.setEnabled(enabled)

    def add_files_dialog(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            self.t("choose_programs_title"),
            str(Path.home() / "Desktop"),
            self.t("program_filter"),
        )
        self.add_paths(paths)

    def add_paths(self, paths: list[str]) -> None:
        shortcut_paths = [path for path in paths if path and path.lower().endswith(".lnk")]
        batched_shortcut_infos = shortcut_infos(shortcut_paths)
        added = []
        for path in paths:
            if not path:
                continue
            shortcut_data = (
                batched_shortcut_infos.get(str(Path(path)).casefold(), {})
                if path.lower().endswith(".lnk")
                else None
            )
            item = item_from_path(path, shortcut_data)
            self.store.items.append(item)
            added.append(item)

        if not added:
            return

        if not self.store.save():
            return
        self.refresh_categories()
        self.refresh_list()
        self.select_item(added[-1].id)
        self.statusBar().showMessage(self.t("status_added_count", count=len(added)))

    def add_uri_dialog(self) -> None:
        dialog = UriDialog(self.store.categories(), self.skin.language, self)
        item: LauncherItem | None = None
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                item = dialog.to_item()
        finally:
            dialog.deleteLater()
        if item is None:
            return
        self.store.items.append(item)
        if not self.store.save():
            return
        self.refresh_categories()
        self.refresh_list()
        self.select_item(item.id)
        self.statusBar().showMessage(self.t("status_added", name=item.name))

    def import_steam_games(self) -> None:
        if self.steam_import_thread is not None and self.steam_import_thread.isRunning():
            QMessageBox.information(
                self,
                self.t("steam_import_title"),
                self.t("steam_import_busy_message"),
            )
            return

        thread = QThread(self)
        worker = SteamImportWorker()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self.on_steam_games_loaded)
        worker.failed.connect(self.on_steam_import_failed)
        worker.cancelled.connect(thread.quit)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.cancelled.connect(worker.deleteLater)
        worker.finished.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self.on_steam_import_thread_finished)
        self.steam_import_thread = thread
        self.steam_import_worker = worker
        self.steam_import_button.setEnabled(False)
        self.statusBar().showMessage(self.t("status_steam_import_scanning"))
        self.show_loading_overlay(self.t("steam_import_loading"))
        thread.start()

    def on_steam_import_thread_finished(self) -> None:
        if hasattr(self, "steam_import_button"):
            self.steam_import_button.setEnabled(True)
        self.hide_loading_overlay()
        self.steam_import_thread = None
        self.steam_import_worker = None
        if self._close_after_steam_import:
            self._close_after_steam_import = False
            QTimer.singleShot(0, self.close)

    def on_steam_import_failed(self, error: str) -> None:
        QMessageBox.warning(
            self,
            self.t("steam_import_title"),
            self.t("steam_import_error_message", error=error),
        )
        self.statusBar().showMessage(self.t("status_ready"))

    def on_steam_games_loaded(self, games: object) -> None:
        if not isinstance(games, list):
            games = []
        self.apply_steam_games(games)

    def apply_steam_games(self, games: list[dict[str, str]]) -> None:
        if not games:
            QMessageBox.information(
                self,
                self.t("steam_import_title"),
                self.t("steam_none_message"),
            )
            self.statusBar().showMessage(self.t("status_ready"))
            return

        existing_by_path = {item.path.strip().lower(): item for item in self.store.items}
        added_items: list[LauncherItem] = []
        updated_items: list[LauncherItem] = []
        for game in games:
            uri = game["uri"]
            existing = existing_by_path.get(uri.lower())
            if existing:
                changed = False
                if game["icon_path"] and not existing.icon_path.strip():
                    existing.icon_path = game["icon_path"]
                    changed = True
                if game["install_path"] and not existing.working_dir.strip():
                    existing.working_dir = game["install_path"]
                    changed = True
                if changed:
                    updated_items.append(existing)
                continue
            item = LauncherItem(
                name=game["name"],
                path=uri,
                working_dir=game["install_path"],
                icon_path=game["icon_path"],
                category="Steam",
            )
            self.store.items.append(item)
            added_items.append(item)
            existing_by_path[uri.lower()] = item

        if not added_items and not updated_items:
            QMessageBox.information(
                self,
                self.t("steam_import_title"),
                self.t("steam_all_existing_message", count=len(games)),
            )
            return

        if not self.store.save():
            return
        self.refresh_categories()
        self.refresh_list()
        if added_items:
            self.select_item(added_items[-1].id)
        elif updated_items:
            self.select_item(updated_items[-1].id)

        if added_items and updated_items:
            message = self.t("steam_added_icons_updated_message", added=len(added_items), updated=len(updated_items))
        elif updated_items:
            message = self.t("steam_icons_updated_message", count=len(updated_items))
        else:
            message = self.t("steam_added_message", count=len(added_items))
        QMessageBox.information(
            self,
            self.t("steam_import_title"),
            message,
        )
        self.statusBar().showMessage(message)
        self.request_process_scan()

    def show_steam_login_status(self) -> None:
        status = steam_login_status()
        installed = self.t("yes") if status["installed"] else self.t("no")
        running = self.t("yes") if status["running"] else self.t("no")
        likely_login = self.t("yes") if status["likely_login_available"] else self.t("no_or_unknown")
        roots = "\n".join(f"- {root}" for root in status["roots"]) or f"- {self.t('not_found_value')}"
        recent_user = status["recent_user"]

        if recent_user:
            name = recent_user["persona"] or recent_user["account"] or recent_user["steam_id"]
            auto_login = self.t("yes") if recent_user["allow_auto_login"] == "1" else self.t("no_or_unknown")
            user_line = f"{name}\n{self.t('steam_auto_login', value=auto_login)}"
        else:
            user_line = self.t("steam_no_user")

        QMessageBox.information(
            self,
            self.t("steam_login_status_title"),
            self.t(
                "steam_login_status_message",
                installed=installed,
                running=running,
                likely_login=likely_login,
                user_line=user_line,
                roots=roots,
            ),
        )

    def select_item(self, item_id: str) -> bool:
        for index in range(self.list_widget.count()):
            list_item = self.list_widget.item(index)
            if list_item.data(Qt.ItemDataRole.UserRole) == item_id:
                self.list_widget.setCurrentItem(list_item)
                self.list_widget.scrollToItem(list_item)
                return True
        return False

    def save_selected(self) -> None:
        item = self.store.get(self.selected_id)
        if not item:
            return

        old_process_fingerprint = item_process_fingerprint(item)
        old_target_key = item_launch_target_key(item)
        name = self.name_edit.text().strip()
        path = self.path_edit.text().strip()
        if not name or not path:
            QMessageBox.information(self, self.t("missing_value_title"), self.t("missing_save_message"))
            return

        old_path = item.path.strip()
        old_shortcut = item.shortcut_path.strip()
        old_icon = normalize_icon_location(item.icon_path.strip())
        path_changed_by_user = self.path_manually_edited and path != old_path
        if path_changed_by_user:
            self.shortcut_path_edit.clear()
            self.arguments_edit.clear()
            if not is_uri(path) and Path(path).exists():
                path_obj = Path(path)
                self.working_dir_edit.setText(str(path_obj.parent))
                current_icon = normalize_icon_location(self.icon_path_edit.text().strip())
                old_icon_sources = {
                    normalize_icon_location(old_path),
                    normalize_icon_location(old_shortcut),
                    old_icon,
                    "",
                }
                if current_icon in old_icon_sources:
                    self.icon_path_edit.setText(path)

        item.name = name
        item.path = path
        item.shortcut_path = self.shortcut_path_edit.text().strip()
        item.arguments = self.arguments_edit.text().strip()
        item.working_dir = self.working_dir_edit.text().strip()
        item.icon_path = self.icon_path_edit.text().strip()
        item.category = self.category_edit.currentText().strip() or "General"
        item.favorite = self.favorite_check.isChecked()
        item.allow_multiple_instances = self.allow_multiple_check.isChecked()

        if not self.store.save():
            self.on_selection_changed(self.list_widget.currentItem(), None)
            return
        if item_process_fingerprint(item) != old_process_fingerprint:
            self.process_states.pop(item.id, None)
            self.pending_closes.pop(item.id, None)
            pending_launch = self.pending_launch_checks.pop(item.id, None)
            if pending_launch is not None:
                pending_launch.future.cancel()
            self.launch_cooldowns.pop(old_target_key, None)
            self.launch_cooldowns.pop(item_launch_target_key(item), None)
        self.refresh_categories()
        self.refresh_list()
        self.select_item(item.id)
        self.path_manually_edited = False
        self.statusBar().showMessage(self.t("status_saved", name=item.name))
        self.request_process_scan()

    def activate_selected(self) -> None:
        item = self.store.get(self.selected_id)
        if item is None:
            return
        if self.runtime_state_for_item(item).running:
            self.request_item_close(item.id)
        else:
            self.launch_item(item)

    def launch_selected(self) -> None:
        item = self.store.get(self.selected_id)
        if item is not None:
            self.launch_item(item)

    def launch_item_by_id(self, item_id: str) -> None:
        item = self.store.get(item_id)
        if item is not None:
            self.launch_item(item)

    def launch_item(self, item: LauncherItem) -> None:
        state = self.runtime_state_for_item(item)
        if self.item_launch_blocked(item, state):
            status_key = (
                "status_launch_blocked"
                if state.running
                else "status_launch_checking"
            )
            self.statusBar().showMessage(self.t(status_key, name=item.name))
            self.update_visible_item_runtime(item)
            self.update_launch_controls(self.store.get(self.selected_id))
            return
        if item.allow_multiple_instances:
            self.execute_item_launch(item)
            return
        self.start_single_launch_check(item)

    def launch_parameters(self, item: LauncherItem) -> tuple[str, str, str] | None:
        shortcut_path = item.shortcut_path.strip()
        path = shortcut_path or item.path.strip()
        arguments = "" if shortcut_path else item.arguments.strip()
        if not path:
            return None
        if not is_uri(path) and not Path(path).exists():
            QMessageBox.warning(self, self.t("not_found_title"), self.t("not_found_message", path=path))
            return None

        working_dir = item.working_dir.strip()
        if working_dir and not Path(working_dir).exists():
            working_dir = ""
        return path, arguments, working_dir

    def start_single_launch_check(self, item: LauncherItem) -> None:
        if self.launch_parameters(item) is None:
            return
        target_key = item_launch_target_key(item)
        if self.launch_target_check_pending(item):
            self.statusBar().showMessage(self.t("status_launch_checking", name=item.name))
            return
        self.process_scan_generation += 1
        generation = self.process_scan_generation
        fingerprint = item_process_fingerprint(item)
        items = tuple(LauncherItem(**asdict(value)) for value in self.store.items)
        future = submit_daemon_future(
            build_process_scan_result,
            generation,
            items,
            self._process_cancel_event.is_set,
        )
        self.pending_launch_checks[item.id] = PendingLaunchCheck(
            generation=generation,
            fingerprint=fingerprint,
            target_key=target_key,
            future=future,
        )
        self.statusBar().showMessage(self.t("status_launch_checking", name=item.name))
        self.update_target_launch_visuals(target_key)
        QTimer.singleShot(25, lambda item_id=item.id, value=generation: self.poll_single_launch_check(item_id, value))

    def poll_single_launch_check(self, item_id: str, generation: int) -> None:
        pending = self.pending_launch_checks.get(item_id)
        if pending is None or pending.generation != generation:
            return
        if self._process_monitor_closed:
            self.pending_launch_checks.pop(item_id, None)
            return
        if not pending.future.done():
            QTimer.singleShot(25, lambda: self.poll_single_launch_check(item_id, generation))
            return
        self.pending_launch_checks.pop(item_id, None)
        current = self.store.get(item_id)
        try:
            result = pending.future.result()
        except Exception as exc:
            if current is not None:
                self.statusBar().showMessage(self.t("status_launch_check_failed", name=current.name))
                QMessageBox.warning(
                    self,
                    self.t("launch_error_title"),
                    self.t("launch_error_message", error=exc),
                )
            self.update_target_launch_visuals(pending.target_key)
            return
        if current is None or current.allow_multiple_instances:
            self.update_target_launch_visuals(pending.target_key)
            return
        if (
            item_process_fingerprint(current) != pending.fingerprint
            or item_launch_target_key(current) != pending.target_key
        ):
            self.update_target_launch_visuals(pending.target_key)
            return
        self.apply_process_scan_result(result)
        state = self.runtime_state_for_item(current)
        if state.running:
            self.statusBar().showMessage(self.t("status_launch_blocked", name=current.name))
            self.update_target_launch_visuals(pending.target_key)
            return
        self.execute_item_launch(current)

    def execute_item_launch(self, item: LauncherItem) -> None:
        parameters = self.launch_parameters(item)
        if parameters is None:
            return
        path, arguments, working_dir = parameters

        try:
            shell_execute(path, arguments, working_dir)
            if not item.allow_multiple_instances:
                target_key = item_launch_target_key(item)
                timeout = (
                    STEAM_LAUNCH_PENDING_SECONDS
                    if is_steam_item(item)
                    else DIRECT_LAUNCH_PENDING_SECONDS
                )
                deadline = time.monotonic() + timeout
                self.launch_cooldowns[target_key] = deadline
                self.update_target_launch_visuals(target_key)
                QTimer.singleShot(
                    int(timeout * 1000) + 50,
                    lambda key=target_key, value=deadline: self.expire_launch_cooldown(key, value),
                )
            self.statusBar().showMessage(self.t("status_launched", name=item.name))
            for delay in (200, 800, 1800):
                QTimer.singleShot(delay, self.request_process_scan)
        except Exception as exc:
            QMessageBox.critical(self, self.t("launch_error_title"), self.t("launch_error_message", error=exc))

    def expire_launch_cooldown(self, target_key: str, deadline: float) -> None:
        if self.launch_cooldowns.get(target_key) != deadline or time.monotonic() < deadline:
            return
        self.launch_cooldowns.pop(target_key, None)
        self.update_target_launch_visuals(target_key)

    def update_target_launch_visuals(self, target_key: str) -> None:
        for candidate in self.store.items:
            if item_launch_target_key(candidate) == target_key:
                self.update_visible_item_runtime(candidate)
        self.update_launch_controls(self.store.get(self.selected_id))

    def current_process_state_for_action(self, item: LauncherItem) -> ItemProcessState:
        snapshot = (
            self.process_snapshot
            if isinstance(self.process_snapshot, ProcessSnapshotIndex)
            else ProcessSnapshotIndex.build(self.process_snapshot)
        )
        if is_steam_item(item):
            appid = steam_appid_from_uri(item.path)
            trusted_install = trusted_steam_install_directory(appid) if appid else ""
            trusted_installs = {appid: trusted_install} if appid and trusted_install else {}
            state = item_process_state(item, snapshot, trusted_installs)
        else:
            state = item_process_state(item, snapshot)
        self.process_states[item.id] = state
        self.update_visible_item_runtime(item)
        self.update_launch_controls(self.store.get(self.selected_id))
        return state

    def request_item_close(self, item_id: str) -> None:
        item = self.store.get(item_id)
        if item is None or item_id in self.pending_closes:
            return
        state = self.current_process_state_for_action(item)
        if not state.running:
            return
        answer = QMessageBox.question(
            self,
            self.t("terminate_title"),
            self.t("terminate_message", name=item.name, count=len(state.identities)),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        result: GracefulCloseResult = request_graceful_close(state.identities)
        if not result.signaled:
            error = "\n".join(result.errors) or self.t("terminate_not_supported")
            QMessageBox.warning(
                self,
                self.t("terminate_error_title"),
                self.t("terminate_error_message", error=error),
            )
            self.request_process_scan()
            return
        self.pending_closes[item.id] = PendingClose(
            identities=result.verified,
            deadline=time.monotonic() + PROCESS_CLOSE_GRACE_SECONDS,
        )
        self.statusBar().showMessage(self.t("status_terminating", name=item.name))
        self.update_launch_controls(self.store.get(self.selected_id))
        if result.errors or result.rejected:
            details = "\n".join(result.errors)
            if result.rejected:
                rejected_note = self.t("terminate_not_supported")
                details = f"{details}\n{rejected_note}".strip()
            QMessageBox.warning(
                self,
                self.t("terminate_error_title"),
                self.t("terminate_error_message", error=details),
            )
        for delay in (200, 1000, int(PROCESS_CLOSE_GRACE_SECONDS * 1000)):
            QTimer.singleShot(delay, self.request_process_scan)

    def force_terminate_item(self, item_id: str) -> None:
        item = self.store.get(item_id)
        if item is None:
            return
        state = self.current_process_state_for_action(item)
        if not state.running:
            return
        answer = QMessageBox.warning(
            self,
            self.t("force_terminate_title"),
            self.t("force_terminate_message", name=item.name, count=len(state.identities)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        result: ForceTerminateResult = force_terminate_verified(state.identities)
        if result.terminated:
            self.pending_closes.pop(item.id, None)
            self.launch_cooldowns.pop(item_launch_target_key(item), None)
            self.statusBar().showMessage(self.t("status_force_terminated", name=item.name))
            for delay in (100, 500, 1200):
                QTimer.singleShot(delay, self.request_process_scan)
        if result.errors or (not result.terminated and result.rejected):
            details = "\n".join(result.errors)
            if not details:
                details = self.t("terminate_not_supported")
            QMessageBox.warning(
                self,
                self.t("terminate_error_title"),
                self.t("force_terminate_error_message", error=details),
            )

    def set_item_allow_multiple_instances(self, item_id: str, enabled: bool) -> None:
        item = self.store.get(item_id)
        if item is None or item.allow_multiple_instances == bool(enabled):
            return
        previous = item.allow_multiple_instances
        item.allow_multiple_instances = bool(enabled)
        if not self.store.save():
            item = self.store.get(item_id)
            if item is not None:
                item.allow_multiple_instances = previous
            return
        pending_launch = self.pending_launch_checks.pop(item_id, None)
        if pending_launch is not None:
            pending_launch.future.cancel()
        if item.allow_multiple_instances:
            self.launch_cooldowns.pop(item_launch_target_key(item), None)
        if self.selected_id == item_id:
            self.allow_multiple_check.setChecked(item.allow_multiple_instances)
        self.update_visible_item_runtime(item)
        self.update_launch_controls(self.store.get(self.selected_id))

    def remove_selected(self) -> None:
        item = self.store.get(self.selected_id)
        if not item:
            return
        if item.favorite:
            self.statusBar().showMessage(self.t("status_remove_favorite_locked", name=item.name))
            self.update_remove_controls(item)
            return
        answer = QMessageBox.question(self, self.t("remove_title"), self.t("remove_message", name=item.name))
        if answer == QMessageBox.StandardButton.Yes:
            target_key = item_launch_target_key(item)
            self.store.remove(item.id)
            if not self.store.save():
                return
            pending_launch = self.pending_launch_checks.pop(item.id, None)
            if pending_launch is not None:
                pending_launch.future.cancel()
            self.pending_closes.pop(item.id, None)
            self.process_states.pop(item.id, None)
            self.launch_cooldowns.pop(target_key, None)
            self.selected_id = None
            self.refresh_categories()
            self.refresh_list()
            self.clear_detail()
            self.set_detail_enabled(False)

    def open_location(self) -> None:
        item = self.store.get(self.selected_id)
        if not self.can_open_item_location(item):
            return
        assert item is not None
        path = Path(item.shortcut_path or item.path)
        if not path.exists():
            return
        try:
            if WINDOWS and path.is_file():
                target = str(path.resolve())
                subprocess.Popen(f'explorer.exe /select,"{target}"')
            else:
                folder = path.parent if path.is_file() else path
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.resolve())))
        except Exception as exc:
            self.statusBar().showMessage(self.t("status_open_location_error", error=exc))

    def browse_path(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("choose_file_title"),
            str(Path.home()),
            self.t("program_filter"),
        )
        if path:
            if path.lower().endswith(".lnk"):
                self.shortcut_path_edit.setText(path)
                info = shortcut_info(path)
                if info.get("TargetPath"):
                    self.path_edit.setText(info["TargetPath"])
                else:
                    self.path_edit.setText(path)
                if info.get("Arguments") and not self.arguments_edit.text().strip():
                    self.arguments_edit.setText(info["Arguments"])
                if info.get("WorkingDirectory") and not self.working_dir_edit.text().strip():
                    self.working_dir_edit.setText(info["WorkingDirectory"])
                icon_path = normalize_icon_location(info.get("IconLocation", ""))
                if icon_path and not self.icon_path_edit.text().strip():
                    self.icon_path_edit.setText(icon_path)
                elif not self.icon_path_edit.text().strip():
                    self.icon_path_edit.setText(path)
            else:
                self.path_edit.setText(path)
                if not self.working_dir_edit.text().strip():
                    self.working_dir_edit.setText(str(Path(path).parent))
                if not self.icon_path_edit.text().strip():
                    self.icon_path_edit.setText(path)
        self.path_manually_edited = False

    def browse_shortcut(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("choose_shortcut_title"),
            str(Path.home() / "Desktop"),
            self.t("shortcut_filter"),
        )
        if not path:
            return

        self.shortcut_path_edit.setText(path)
        info = shortcut_info(path)
        if info.get("TargetPath") and not self.path_edit.text().strip():
            self.path_edit.setText(info["TargetPath"])
        if info.get("Arguments") and not self.arguments_edit.text().strip():
            self.arguments_edit.setText(info["Arguments"])
        if info.get("WorkingDirectory") and not self.working_dir_edit.text().strip():
            self.working_dir_edit.setText(info["WorkingDirectory"])
        icon_path = normalize_icon_location(info.get("IconLocation", ""))
        if icon_path and not self.icon_path_edit.text().strip():
            self.icon_path_edit.setText(icon_path)
        self.path_manually_edited = False

    def browse_working_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self,
            self.t("choose_working_folder_title"),
            self.working_dir_edit.text() or str(Path.home()),
        )
        if path:
            self.working_dir_edit.setText(path)

    def browse_icon(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("choose_icon_title"),
            str(Path.home()),
            self.t("icon_filter"),
        )
        if path:
            self.icon_path_edit.setText(path)

    def add_process_context_actions(self, menu: QMenu, item: LauncherItem) -> None:
        state = self.runtime_state_for_item(item)
        run_action = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay),
            self.t("run"),
            menu,
        )
        run_action.setEnabled(not self.item_launch_blocked(item, state))
        run_action.triggered.connect(lambda _checked=False, item_id=item.id: self.launch_item_by_id(item_id))
        menu.addAction(run_action)

        if state.running:
            close_action = QAction(
                self.style().standardIcon(QStyle.StandardPixmap.SP_MediaStop),
                self.t("terminate"),
                menu,
            )
            close_action.triggered.connect(
                lambda _checked=False, item_id=item.id: self.request_item_close(item_id)
            )
            force_action = QAction(
                self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxCritical),
                self.t("force_terminate"),
                menu,
            )
            force_action.triggered.connect(
                lambda _checked=False, item_id=item.id: self.force_terminate_item(item_id)
            )
            menu.addAction(close_action)
            menu.addAction(force_action)

        allow_multiple_action = QAction(self.t("allow_multiple_instances"), menu)
        allow_multiple_action.setCheckable(True)
        allow_multiple_action.setChecked(item.allow_multiple_instances)
        allow_multiple_action.setToolTip(self.t("allow_multiple_instances_hint"))
        allow_multiple_action.triggered.connect(
            lambda checked, item_id=item.id: self.set_item_allow_multiple_instances(item_id, checked)
        )
        menu.addAction(allow_multiple_action)

    def open_context_menu(self, point: QPoint) -> None:
        list_item = self.list_widget.itemAt(point)
        if not list_item:
            if self.icon_only:
                menu = QMenu(self)
                exit_icon_only_action = QAction(
                    self.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarNormalButton),
                    self.t("icon_only_exit"),
                    menu,
                )
                exit_icon_only_action.triggered.connect(
                    lambda: self.apply_icon_only_mode(False, save=True, show_status=True)
                )
                menu.addAction(exit_icon_only_action)
                try:
                    menu.exec(self.list_widget.mapToGlobal(point))
                finally:
                    menu.deleteLater()
            return
        if self.icon_only:
            self.list_widget.setCurrentItem(list_item)
            menu = QMenu(self)
            exit_icon_only_action = QAction(
                self.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarNormalButton),
                self.t("icon_only_exit"),
                menu,
            )
            exit_icon_only_action.triggered.connect(lambda: self.apply_icon_only_mode(False, save=True, show_status=True))
            item = self.store.get(list_item.data(Qt.ItemDataRole.UserRole))
            if item is not None:
                self.add_process_context_actions(menu, item)
            menu.addSeparator()
            menu.addAction(exit_icon_only_action)
            try:
                menu.exec(self.list_widget.mapToGlobal(point))
            finally:
                menu.deleteLater()
            return
        if list_item.data(ADD_ACTION_ROLE):
            menu = QMenu(self)
            add_action = QAction(
                self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogNewFolder),
                self.t("add_program"),
                menu,
            )
            add_action.triggered.connect(self.add_files_dialog)
            menu.addAction(add_action)
            try:
                menu.exec(self.list_widget.mapToGlobal(point))
            finally:
                menu.deleteLater()
            return
        self.list_widget.setCurrentItem(list_item)

        menu = QMenu(self)
        location_action = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon),
            self.t("open_location"),
            menu,
        )
        remove_action = QAction(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon), self.t("remove"), menu)
        item = self.store.get(self.selected_id)
        if item is None:
            menu.deleteLater()
            return
        location_action.setEnabled(self.can_open_item_location(item))
        remove_action.setEnabled(self.can_remove_item(item))
        if item is not None and item.favorite:
            remove_action.setToolTip(self.t("remove_favorite_disabled"))
            remove_action.setStatusTip(self.t("remove_favorite_disabled"))

        location_action.triggered.connect(self.open_location)
        remove_action.triggered.connect(self.remove_selected)

        self.add_process_context_actions(menu, item)
        menu.addSeparator()
        menu.addAction(location_action)
        menu.addSeparator()
        menu.addAction(remove_action)
        try:
            menu.exec(self.list_widget.mapToGlobal(point))
        finally:
            menu.deleteLater()

    def toggle_item_favorite(self, item_id: str | None) -> None:
        item = self.store.get(item_id)
        if not item:
            return
        item.favorite = not item.favorite
        self.favorite_check.setChecked(item.favorite)
        if not self.store.save():
            self.on_selection_changed(self.list_widget.currentItem(), None)
            return
        self.refresh_categories()
        self.refresh_list()
        if not self.select_item(item.id):
            self.selected_id = None
            self.clear_detail()
            self.set_detail_enabled(False)
        else:
            self.update_remove_controls(item)
        self.refresh_status_display()
        status_key = "status_favorite_added" if item.favorite else "status_favorite_removed"
        self.statusBar().showMessage(self.t(status_key, name=item.name))


def rgba(value: str, alpha: int) -> str:
    color = qcolor(value)
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"


def shade(value: str, percent: int) -> str:
    color = qcolor(value)
    if percent > 100:
        return color.lighter(percent).name()
    if percent < 100:
        return color.darker(round(10000 / max(1, percent))).name()
    return color.name()


def border_image_rule(value: str, border: int) -> str:
    path = skin_asset_path(value)
    if path is None:
        return ""
    asset = path.as_posix()
    border = max(0, border)
    return f'border-image: url("{asset}") {border} {border} {border} {border} stretch stretch;'


def apply_style(app: QApplication, skin: SkinSettings | None = None) -> None:
    skin = skin or SkinSettings()
    palette = skin.palette()
    ui = skin_ui_patch(skin)
    assets = skin_asset_patch(skin)
    panel_radius = int_patch_value(ui, "panel_radius", 8, 0, 24)
    control_radius = int_patch_value(ui, "control_radius", 6, 0, 18)
    button_radius = int_patch_value(ui, "button_radius", 6, 0, 18)
    list_radius = int_patch_value(ui, "list_radius", 8, 0, 24)
    list_item_radius = int_patch_value(ui, "list_item_radius", 8, 0, 24)
    panel_border_width = int_patch_value(ui, "panel_border_width", 1, 0, 4)
    control_border_width = int_patch_value(ui, "control_border_width", 1, 0, 4)
    button_border_width = int_patch_value(ui, "button_border_width", 1, 0, 4)
    selection_border_width = int_patch_value(ui, "selection_border_width", 1, 0, 4)
    input_image_slice = int_patch_value(ui, "input_image_slice", 10, 0, 36)
    button_image_slice = int_patch_value(ui, "button_image_slice", 12, 0, 36)
    selection_image_slice = int_patch_value(ui, "selection_image_slice", 10, 0, 36)
    scrollbar_width = int_patch_value(ui, "scrollbar_width", 12, 8, 22)
    scrollbar_margin = int_patch_value(ui, "scrollbar_margin", 3, 0, 8)
    scrollbar_radius = int_patch_value(ui, "scrollbar_radius", max(4, scrollbar_width // 2), 0, 16)
    scrollbar_handle_radius = int_patch_value(ui, "scrollbar_handle_radius", max(4, (scrollbar_width - 2) // 2), 0, 16)
    scrollbar_min_length = int_patch_value(ui, "scrollbar_min_length", 34, 20, 90)
    base_font_size = int_patch_value(ui, "base_font_size", 13, 10, 18)
    detail_title_font_size = int_patch_value(ui, "detail_title_font_size", 20, 15, 28)
    label_font_size = int_patch_value(ui, "label_font_size", 13, 10, 18)
    control_font_size = int_patch_value(ui, "control_font_size", 13, 10, 18)
    button_font_size = int_patch_value(ui, "button_font_size", 13, 10, 18)
    hint_font_size = int_patch_value(ui, "hint_font_size", 13, 10, 18)
    has_image = background_image_path(skin.background_image) is not None
    opacity = max(0, min(100, int(skin.panel_opacity)))
    border_opacity = max(0, min(100, int(getattr(skin, "border_opacity", 100))))
    panel_alpha = int(255 * (opacity / 100))
    if has_image:
        detail_alpha = alpha_patch_value(ui, "detail_panel_alpha", panel_alpha)
        list_alpha = alpha_patch_value(ui, "list_panel_alpha", max(0, panel_alpha - 34))
        input_alpha = alpha_patch_value(ui, "input_alpha", min(255, max(42, panel_alpha + 24)))
        button_alpha = alpha_patch_value(ui, "button_alpha", min(255, max(44, panel_alpha + 20)))
        button_hover_alpha = alpha_patch_value(ui, "button_hover_alpha", min(255, max(72, panel_alpha + 38)))
        disabled_alpha = alpha_patch_value(ui, "disabled_alpha", max(24, panel_alpha - 45))
        status_alpha = alpha_patch_value(ui, "status_alpha", max(0, panel_alpha - 35))
        selection_alpha = alpha_patch_value(ui, "selection_alpha", min(255, max(96, panel_alpha + 46)))
        border_alpha = alpha_patch_value(ui, "border_alpha", 210)
    else:
        detail_alpha = list_alpha = input_alpha = button_alpha = button_hover_alpha = 255
        disabled_alpha = 150
        status_alpha = 255
        selection_alpha = 255
        border_alpha = 255

    border_alpha = int(border_alpha * (border_opacity / 100))
    detail_bg = rgba(palette["panel"], detail_alpha)
    input_bg = rgba(palette["panel_alt"], input_alpha)
    list_bg = rgba(palette["base"], list_alpha)
    button_hover = rgba(palette["button_hover"], button_hover_alpha)
    disabled_bg = rgba(palette["panel"], disabled_alpha)
    status_bg = rgba(palette["base"], status_alpha)
    status_cell_bg = rgba(palette["panel"], min(255, max(58, status_alpha + 24)))
    selection_bg = rgba(palette["selection"], selection_alpha)
    border_color = rgba(palette["border"], border_alpha)
    disabled_border = rgba(palette["border"], min(140, border_alpha))
    selection_border = rgba(
        palette["selection_border"],
        min(255, max(int(selection_alpha * (border_opacity / 100)), border_alpha)),
    )
    focus_border = rgba(palette["focus"], border_alpha)
    accent_border = rgba(palette["accent"], border_alpha)
    scrollbar_bg = rgba(palette["panel_alt"], min(180, max(40, list_alpha)))
    scrollbar_handle = rgba(palette["accent"], min(240, max(150, selection_alpha)))
    scrollbar_handle_hover = rgba(palette["selection_border"], min(255, max(190, selection_alpha)))
    scrollbar_border = rgba(palette["border"], min(180, border_alpha))
    scrollbar_handle_border = rgba(palette["border"], min(230, border_alpha))
    input_image = border_image_rule(assets.get("input", ""), input_image_slice)
    input_focus_image = border_image_rule(assets.get("input_focus", ""), input_image_slice)
    button_image = border_image_rule(assets.get("button", ""), button_image_slice)
    button_hover_image = border_image_rule(assets.get("button_hover", ""), button_image_slice)
    button_pressed_image = border_image_rule(assets.get("button_pressed", ""), button_image_slice)
    list_selection_image = border_image_rule(assets.get("list_selection", ""), selection_image_slice)

    if input_image:
        input_style = f"""
            background: transparent;
            border: {input_image_slice}px solid transparent;
            {input_image}
            padding: 4px 10px;
        """
        input_focus_style = f"""
            border-color: transparent;
            {input_focus_image or input_image}
        """
        disabled_input_style = f"""
            background: transparent;
            border-color: transparent;
            {input_image}
        """
    else:
        input_style = f"""
            background: {input_bg};
            border: {control_border_width}px solid {border_color};
            border-radius: {control_radius}px;
            padding: 7px 9px;
        """
        input_focus_style = f"border-color: {focus_border};"
        disabled_input_style = f"""
            background: {disabled_bg};
            border-color: {disabled_border};
        """

    if button_image:
        button_style = f"""
            background: transparent;
            border: {button_image_slice}px solid transparent;
            {button_image}
            padding: 3px 10px;
        """
        button_hover_style = f"""
            background: transparent;
            border-color: transparent;
            {button_hover_image or button_image}
        """
        button_pressed_style = f"""
            background: transparent;
            border-color: transparent;
            {button_pressed_image or button_hover_image or button_image}
        """
        disabled_button_style = f"""
            background: transparent;
            border-color: transparent;
            {button_image}
        """
    else:
        button_top = rgba(shade(palette["button"], 118), button_alpha)
        button_bottom = rgba(shade(palette["button"], 92), button_alpha)
        button_hover_top = rgba(shade(palette["button_hover"], 120), button_hover_alpha)
        button_hover_bottom = rgba(shade(palette["button_hover"], 96), button_hover_alpha)
        button_style = f"""
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {button_top}, stop:1 {button_bottom});
            border: {button_border_width}px solid {border_color};
            border-radius: {button_radius}px;
            padding: 7px 10px;
        """
        button_hover_style = f"""
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {button_hover_top}, stop:1 {button_hover_bottom});
            border-color: {accent_border};
        """
        button_pressed_style = f"""
            background: {rgba(shade(palette["selection"], 92), selection_alpha)};
            border-color: {selection_border};
        """
        disabled_button_style = f"""
            background: {disabled_bg};
            border-color: {disabled_border};
        """

    if list_selection_image:
        list_selection_style = f"""
            background: transparent;
            border: {selection_image_slice}px solid transparent;
            {list_selection_image}
        """
    else:
        list_selection_style = f"""
            background: {selection_bg};
            border: {selection_border_width}px solid {selection_border};
        """

    if has_image:
        detail_panel_bg = detail_bg
        list_panel_bg = list_bg
    else:
        detail_panel_bg = (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {shade(palette['panel'], 108)}, stop:1 {shade(palette['panel'], 96)})"
        )
        list_panel_bg = (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {shade(palette['base'], 114)}, stop:1 {palette['base']})"
        )

    app.setStyle("Fusion")
    app.setStyleSheet(
        f"""
        QMainWindow {{
            background: {palette["base"]};
            color: {palette["text"]};
        }}
        QWidget {{
            font-family: "Malgun Gothic";
            font-size: {base_font_size}px;
        }}
        QWidget#rootWidget {{
            background: transparent;
        }}
        QWidget#contentArea {{
            background: transparent;
        }}
        QDialog#skinDialog {{
            background: {palette["panel"]};
            color: {palette["text"]};
        }}
        QDialog#skinDialog QGroupBox {{
            color: {palette["text"]};
            font-weight: 700;
            border: {panel_border_width}px solid {border_color};
            border-radius: {panel_radius}px;
            margin-top: 12px;
            padding: 12px 10px 10px 10px;
            background: {rgba(palette["panel_alt"], max(70, min(210, detail_alpha)))};
        }}
        QDialog#skinDialog QGroupBox::title {{
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 10px;
            padding: 0 6px;
            color: {palette["text"]};
        }}
        QLabel#skinNotice {{
            color: {palette["muted"]};
            font-size: {max(10, hint_font_size - 1)}px;
        }}
        QMessageBox {{
            background: {palette["panel"]};
            color: {palette["text"]};
        }}
        QMessageBox QLabel {{
            background: transparent;
            color: {palette["text"]};
        }}
        QFrame#titleBar {{
            background: transparent;
            border: none;
        }}
        QLabel#appTitle {{
            color: {palette["text"]};
            font-size: 18px;
            font-weight: 800;
            padding-left: 2px;
        }}
        QFrame#mainPanel {{
            background: transparent;
        }}
        QFrame#compactActionBar {{
            background: transparent;
            border: none;
        }}
        QFrame#sideToolbar {{
            background: transparent;
            border: none;
        }}
        QFrame#compactStatusDisplay, QFrame#detailStatusDisplay {{
            background: {status_bg};
            border: {panel_border_width}px solid {border_color};
            border-radius: {control_radius}px;
        }}
        QFrame#statusDisplayCell {{
            background: {status_cell_bg};
            border: {control_border_width}px solid {disabled_border};
            border-radius: {max(3, control_radius - 2)}px;
        }}
        QLabel#statusDisplayName {{
            color: {palette["muted"]};
            font-size: {max(10, hint_font_size - 2)}px;
            font-weight: 700;
            padding: 0;
        }}
        QLabel#statusDisplayValue {{
            color: {palette["text"]};
            font-size: {hint_font_size}px;
            padding: 0;
        }}
        QFrame#detailPanel {{
            background: {detail_panel_bg};
            border: {panel_border_width}px solid {border_color};
            border-radius: {panel_radius}px;
        }}
        QLabel {{
            color: {palette["muted"]};
            font-size: {label_font_size}px;
        }}
        QLabel#panelTitle {{
            color: {palette["text"]};
            font-size: {detail_title_font_size}px;
            font-weight: 700;
            padding-bottom: 10px;
        }}
        QLabel#hint {{
            color: {palette["muted"]};
            font-size: {hint_font_size}px;
            padding-top: 10px;
        }}
        QLineEdit, QComboBox {{
            color: {palette["text"]};
            font-size: {control_font_size}px;
            selection-background-color: {palette["selection"]};
            {input_style}
        }}
        QLineEdit:focus, QComboBox:focus {{
            {input_focus_style}
        }}
        QComboBox QAbstractItemView {{
            background: {input_bg};
            color: {palette["text"]};
            border: {control_border_width}px solid {border_color};
            selection-background-color: {selection_bg};
            selection-color: {palette["text"]};
            outline: 0;
        }}
        QComboBox QAbstractItemView::item {{
            min-height: 26px;
            padding: 6px 10px;
        }}
        QComboBox QAbstractItemView::item:selected {{
            background: {selection_bg};
            color: {palette["text"]};
        }}
        QPushButton, QToolButton {{
            color: {palette["text"]};
            font-size: {button_font_size}px;
            {button_style}
        }}
        QPushButton:hover, QToolButton:hover {{
            {button_hover_style}
        }}
        QPushButton:pressed, QToolButton:pressed {{
            {button_pressed_style}
        }}
        QPushButton:checked, QToolButton:checked {{
            background: {selection_bg};
            border-color: {accent_border};
        }}
        QPushButton:disabled, QToolButton:disabled {{
            color: {rgba(palette["muted"], 150)};
            {disabled_button_style}
        }}
        QPushButton#windowCloseButton {{
            border-image: none;
            background: transparent;
            border: 1px solid transparent;
            border-radius: {button_radius}px;
            color: {palette["muted"]};
            font-weight: 800;
            padding: 0;
        }}
        QPushButton#windowCloseButton:hover {{
            border-image: none;
            background: rgba(190, 50, 68, 0.88);
            border-color: rgba(255, 115, 130, 0.95);
            color: white;
        }}
        QPushButton#windowCloseButton:pressed {{
            border-image: none;
            background: rgba(150, 34, 48, 0.95);
        }}
        QLineEdit:disabled, QComboBox:disabled {{
            color: {rgba(palette["muted"], 150)};
            {disabled_input_style}
        }}
        QCheckBox:disabled {{
            color: {rgba(palette["muted"], 150)};
        }}
        QCheckBox {{
            color: {palette["text"]};
        }}
        QListWidget#appList {{
            background: {list_panel_bg};
            border: {panel_border_width}px solid {border_color};
            border-radius: {list_radius}px;
            padding: 10px;
            outline: none;
        }}
        QListWidget#appList::item {{
            color: {palette["text"]};
            border-radius: {list_item_radius}px;
            padding: 8px;
        }}
        QListWidget#appList::item:selected {{
            {list_selection_style}
        }}
        QListWidget#appList::item:hover {{
            background: {button_hover};
        }}
        QScrollBar:vertical {{
            background: {scrollbar_bg};
            border: 1px solid {scrollbar_border};
            border-radius: {scrollbar_radius}px;
            margin: 8px {scrollbar_margin}px 8px {scrollbar_margin}px;
            width: {scrollbar_width}px;
        }}
        QScrollBar::handle:vertical {{
            background: {scrollbar_handle};
            border: 1px solid {scrollbar_handle_border};
            border-radius: {scrollbar_handle_radius}px;
            min-height: {scrollbar_min_length}px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {scrollbar_handle_hover};
        }}
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {{
            background: transparent;
            border: none;
            height: 0px;
        }}
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {{
            background: transparent;
        }}
        QScrollBar:horizontal {{
            background: {scrollbar_bg};
            border: 1px solid {scrollbar_border};
            border-radius: {scrollbar_radius}px;
            height: {scrollbar_width}px;
            margin: {scrollbar_margin}px 8px {scrollbar_margin}px 8px;
        }}
        QScrollBar::handle:horizontal {{
            background: {scrollbar_handle};
            border: 1px solid {scrollbar_handle_border};
            border-radius: {scrollbar_handle_radius}px;
            min-width: {scrollbar_min_length}px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: {scrollbar_handle_hover};
        }}
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {{
            background: transparent;
            border: none;
            width: 0px;
        }}
        QScrollBar::add-page:horizontal,
        QScrollBar::sub-page:horizontal {{
            background: transparent;
        }}
        QStatusBar {{
            background: {status_bg};
            color: {palette["muted"]};
        }}
        QStatusBar#resizeStatusBar {{
            background: transparent;
            color: transparent;
            border: none;
            min-height: 10px;
            max-height: 12px;
        }}
        QStatusBar#resizeStatusBar QLabel {{
            color: transparent;
        }}
        QMenu {{
            background: {palette["panel"]};
            color: {palette["text"]};
            border: 1px solid {palette["border"]};
        }}
        QMenu::item:selected {{
            background: {palette["selection"]};
        }}
        """
    )


def main() -> int:
    direct_apply_exit = handle_direct_apply_cli(sys.argv[1:])
    if direct_apply_exit is not None:
        return direct_apply_exit

    configure_windows_app_id()
    icon_only_start = "--icon-only" in sys.argv
    qt_args = [arg for arg in sys.argv if arg != "--icon-only"]
    app = QApplication(qt_args)
    single_instance = SingleInstanceGuard(single_instance_server_name())
    if not single_instance.start():
        return 0
    app.aboutToQuit.connect(single_instance.close)
    apply_launcher_icon(app)
    apply_style(app)
    window = MainWindow()
    single_instance.activation_requested.connect(window.handle_duplicate_instance_activation)
    apply_launcher_icon(app, window)
    if icon_only_start:
        window.apply_icon_only_mode(True, save=False, show_status=False)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
