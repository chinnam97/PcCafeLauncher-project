from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


SERVER_NAME = "claude-direct-mcp"
SERVER_VERSION = "0.1.0"


def _json_response(message_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": message_id, "result": result}


def _json_error(message_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": message}}


def _send(message: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def _user_home() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home())


def _prepare_env() -> dict[str, str]:
    env = os.environ.copy()
    home = str(_user_home())
    env.setdefault("USERPROFILE", home)
    env.setdefault("HOME", home)
    env.setdefault("APPDATA", str(Path(home) / "AppData" / "Roaming"))
    env.setdefault("LOCALAPPDATA", str(Path(home) / "AppData" / "Local"))
    env.setdefault("CLAUDE_CONFIG_DIR", str(Path(home) / ".claude"))
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    return env


def _resolve_claude() -> str:
    local_appdata = os.environ.get("LOCALAPPDATA") or str(Path(_user_home()) / "AppData" / "Local")
    claude_root = (
        Path(local_appdata)
        / "Packages"
        / "Claude_pzs8sxrjxfjjc"
        / "LocalCache"
        / "Roaming"
        / "Claude"
        / "claude-code"
    )
    candidates: list[Path] = []
    if claude_root.exists():
        candidates.extend(sorted(claude_root.rglob("claude.exe"), key=lambda p: p.stat().st_mtime, reverse=True))
    for path_entry in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(path_entry) / "claude.exe"
        if candidate.exists():
            candidates.append(candidate)
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError("Claude Code claude.exe was not found.")


def _tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "claude_ask",
            "description": "Ask Claude Code through the authenticated claude -p CLI path.",
            "inputSchema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Prompt to send to Claude.",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Optional working directory for the Claude process.",
                    },
                    "model": {
                        "type": "string",
                        "description": "Optional Claude model alias or model id.",
                    },
                    "timeout_sec": {
                        "type": "integer",
                        "description": "Optional timeout in seconds. Default is 120.",
                        "minimum": 5,
                        "maximum": 600,
                    },
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "claude_auth_status",
            "description": "Return Claude Code authentication status.",
            "inputSchema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {},
            },
        },
    ]


def _run_claude(
    args: list[str],
    cwd: str | None = None,
    timeout: int = 120,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    env = _prepare_env()
    command = [_resolve_claude(), *args]
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        input=stdin_text,
        capture_output=True,
        timeout=timeout,
    )


def _call_auth_status() -> dict[str, Any]:
    completed = _run_claude(["auth", "status"], timeout=30)
    text = completed.stdout.strip() or completed.stderr.strip()
    try:
        structured = json.loads(text)
    except json.JSONDecodeError:
        structured = {"raw": text, "returncode": completed.returncode}
    return {
        "content": [{"type": "text", "text": json.dumps(structured, ensure_ascii=False)}],
        "structuredContent": structured,
        "isError": completed.returncode != 0,
    }


def _call_ask(arguments: dict[str, Any]) -> dict[str, Any]:
    prompt = str(arguments.get("prompt", "")).strip()
    if not prompt:
        return {"content": [{"type": "text", "text": "prompt is required"}], "isError": True}
    cwd = arguments.get("cwd")
    if cwd and not Path(str(cwd)).exists():
        return {"content": [{"type": "text", "text": f"cwd does not exist: {cwd}"}], "isError": True}
    timeout = int(arguments.get("timeout_sec") or 120)
    args = ["-p", prompt, "--output-format", "json", "--permission-mode", "default"]
    model = str(arguments.get("model") or "").strip()
    if model:
        args.extend(["--model", model])
    completed = _run_claude(args, cwd=str(cwd) if cwd else None, timeout=timeout)
    raw = completed.stdout.strip() or completed.stderr.strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {
            "result": raw,
            "is_error": completed.returncode != 0,
            "returncode": completed.returncode,
        }
    result_text = str(data.get("result") or raw)
    is_error = bool(data.get("is_error")) or completed.returncode != 0
    return {
        "content": [{"type": "text", "text": result_text}],
        "structuredContent": data,
        "isError": is_error,
    }


def _handle(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    message_id = message.get("id")
    if method == "initialize":
        return _json_response(
            message_id,
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        )
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return _json_response(message_id, {"tools": _tool_definitions()})
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            if name == "claude_ask":
                return _json_response(message_id, _call_ask(arguments))
            if name == "claude_auth_status":
                return _json_response(message_id, _call_auth_status())
            return _json_error(message_id, -32601, f"Unknown tool: {name}")
        except Exception as exc:  # noqa: BLE001
            return _json_response(
                message_id,
                {"content": [{"type": "text", "text": str(exc)}], "isError": True},
            )
    if message_id is not None:
        return _json_error(message_id, -32601, f"Unknown method: {method}")
    return None


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
            response = _handle(message)
            if response is not None:
                _send(response)
        except Exception as exc:  # noqa: BLE001
            _send(_json_error(None, -32603, str(exc)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
