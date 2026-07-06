from __future__ import annotations

import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any


SERVER_NAME = "claude-direct-mcp"
SERVER_VERSION = "0.2.1"
DEFAULT_TIMEOUT_SEC = 180
MIN_TIMEOUT_SEC = 30
DEFAULT_IDLE_TIMEOUT_SEC = 45
DEFAULT_EFFORT = "low"
DEFAULT_PERMISSION_MODE = "dontAsk"
TOOL_ENABLED_PERMISSION_MODE = "default"
ALLOWED_PERMISSION_MODES = {"acceptEdits", "bypassPermissions", "default", "dontAsk", "plan"}
ALLOWED_EFFORTS = {"low", "medium", "high", "xhigh", "max"}
DEFAULT_SYSTEM_PROMPT = (
    "You are advising Codex on a local software project. "
    "Answer concisely, avoid tool use, do not edit files, and prefer actionable risks or recommendations."
)


class ClaudeTimeoutExpired(subprocess.TimeoutExpired):
    def __init__(
        self,
        cmd: list[str],
        timeout: int,
        *,
        output: str = "",
        stderr: str = "",
        timeout_kind: str = "total",
    ) -> None:
        super().__init__(cmd, timeout, output=output, stderr=stderr)
        self.timeout_kind = timeout_kind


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
            "description": "Ask Claude Code through the authenticated claude -p CLI path with low-latency advisory defaults.",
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
                        "description": "Optional total timeout in seconds. Default is 180.",
                        "minimum": 30,
                        "maximum": 900,
                    },
                    "idle_timeout_sec": {
                        "type": "integer",
                        "description": "Optional stream idle timeout in seconds. Default is 45 when stream=true.",
                        "minimum": 10,
                        "maximum": 300,
                    },
                    "permission_mode": {
                        "type": "string",
                        "description": "Claude permission mode. Default is dontAsk with tools disabled; default when tools are enabled.",
                        "enum": ["acceptEdits", "bypassPermissions", "default", "dontAsk", "plan"],
                    },
                    "effort": {
                        "type": "string",
                        "description": "Claude effort level. Default is low for advisory calls.",
                        "enum": ["low", "medium", "high", "xhigh", "max"],
                    },
                    "use_tools": {
                        "type": "boolean",
                        "description": "Allow Claude built-in tools. Default false for faster advisory responses.",
                    },
                    "stream": {
                        "type": "boolean",
                        "description": "Use stream-json internally and parse the final result. Default true.",
                    },
                    "safe_mode": {
                        "type": "boolean",
                        "description": "Run Claude with --safe-mode to disable customizations. Default false.",
                    },
                    "retry": {
                        "type": "boolean",
                        "description": "Retry once on immediate empty non-timeout failures. Default true.",
                    },
                    "system_prompt": {
                        "type": "string",
                        "description": "Optional concise system prompt override for this call.",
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
        {
            "name": "claude_diagnostics",
            "description": "Return local Claude bridge diagnostics, including executable path and Anthropic API TCP reachability.",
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
    idle_timeout: int | None = None,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    env = _prepare_env()
    command = [_resolve_claude(), *args]
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdin=subprocess.PIPE if stdin_text is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if idle_timeout:
        return _communicate_with_idle_timeout(process, command, timeout, idle_timeout, stdin_text)
    try:
        stdout, stderr = process.communicate(input=stdin_text, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _kill_process_tree(process.pid)
        stdout, stderr = process.communicate()
        raise ClaudeTimeoutExpired(
            command,
            timeout,
            output=_coerce_text(exc.stdout) or stdout,
            stderr=_coerce_text(exc.stderr) or stderr,
            timeout_kind="total",
        ) from exc
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def _kill_process_tree(pid: int) -> None:
    if sys.platform.startswith("win"):
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return
    try:
        os.kill(pid, 9)
    except OSError:
        pass


def _communicate_with_idle_timeout(
    process: subprocess.Popen[str],
    command: list[str],
    timeout: int,
    idle_timeout: int,
    stdin_text: str | None,
) -> subprocess.CompletedProcess[str]:
    stdout_parts: list[str] = []
    stderr_parts: list[str] = []
    output_queue: queue.Queue[tuple[str, str]] = queue.Queue()

    if stdin_text is not None and process.stdin is not None:
        process.stdin.write(stdin_text)
        process.stdin.close()

    def read_lines(name: str, stream: Any) -> None:
        try:
            for line in iter(stream.readline, ""):
                output_queue.put((name, line))
        finally:
            stream.close()

    readers = [
        threading.Thread(target=read_lines, args=("stdout", process.stdout), daemon=True),
        threading.Thread(target=read_lines, args=("stderr", process.stderr), daemon=True),
    ]
    for reader in readers:
        reader.start()

    started_at = time.monotonic()
    last_output_at = started_at
    timed_out_kind = ""
    while process.poll() is None:
        try:
            name, line = output_queue.get(timeout=0.1)
            if name == "stdout":
                stdout_parts.append(line)
            else:
                stderr_parts.append(line)
            last_output_at = time.monotonic()
        except queue.Empty:
            pass
        now = time.monotonic()
        if now - started_at > timeout:
            timed_out_kind = "total"
            break
        if now - last_output_at > idle_timeout:
            timed_out_kind = "idle"
            break

    if timed_out_kind:
        _kill_process_tree(process.pid)
        process.wait(timeout=5)
        _drain_output_queue(output_queue, stdout_parts, stderr_parts)
        raise ClaudeTimeoutExpired(
            command,
            idle_timeout if timed_out_kind == "idle" else timeout,
            output="".join(stdout_parts),
            stderr="".join(stderr_parts),
            timeout_kind=timed_out_kind,
        )

    for reader in readers:
        reader.join(timeout=1)
    _drain_output_queue(output_queue, stdout_parts, stderr_parts)
    return subprocess.CompletedProcess(
        command,
        process.returncode,
        "".join(stdout_parts),
        "".join(stderr_parts),
    )


def _drain_output_queue(
    output_queue: queue.Queue[tuple[str, str]],
    stdout_parts: list[str],
    stderr_parts: list[str],
) -> None:
    while True:
        try:
            name, line = output_queue.get_nowait()
        except queue.Empty:
            break
        if name == "stdout":
            stdout_parts.append(line)
        else:
            stderr_parts.append(line)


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


def _coerce_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _parse_stream_json(raw: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    delta_chunks: list[str] = []
    assistant_chunks: list[str] = []
    events: list[dict[str, Any]] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        events.append(item)
        if item.get("type") == "result":
            result.update(item)
            continue
        if item.get("type") == "assistant":
            message = item.get("message") or {}
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "text":
                    text = str(block.get("text") or "")
                    if text:
                        assistant_chunks.append(text)
            continue
        if item.get("type") == "stream_event":
            event = item.get("event") or {}
            if event.get("type") == "content_block_delta":
                delta = event.get("delta") or {}
                text = str(delta.get("text") or "")
                if text:
                    delta_chunks.append(text)
    if "result" not in result:
        partial_chunks = delta_chunks or assistant_chunks
        if partial_chunks:
            result["result"] = "".join(partial_chunks)
    result.setdefault("events", events[-8:])
    return result


def _parse_claude_output(raw: str, stream: bool) -> dict[str, Any]:
    if stream:
        parsed = _parse_stream_json(raw)
        if parsed:
            return parsed
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"result": raw}


def _effective_timeout(arguments: dict[str, Any]) -> int:
    requested = int(arguments.get("timeout_sec") or DEFAULT_TIMEOUT_SEC)
    return max(MIN_TIMEOUT_SEC, requested)


def _effective_idle_timeout(arguments: dict[str, Any], timeout: int) -> int:
    requested = int(arguments.get("idle_timeout_sec") or DEFAULT_IDLE_TIMEOUT_SEC)
    return min(timeout, max(10, requested))


def _bool_arg(arguments: dict[str, Any], key: str, default: bool) -> bool:
    value = arguments.get(key, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _call_ask(arguments: dict[str, Any]) -> dict[str, Any]:
    prompt = str(arguments.get("prompt", "")).strip()
    if not prompt:
        return {"content": [{"type": "text", "text": "prompt is required"}], "isError": True}
    cwd = arguments.get("cwd")
    if cwd and not Path(str(cwd)).exists():
        return {"content": [{"type": "text", "text": f"cwd does not exist: {cwd}"}], "isError": True}
    timeout = _effective_timeout(arguments)
    use_tools = _bool_arg(arguments, "use_tools", False)
    permission_mode = str(
        arguments.get("permission_mode")
        or (TOOL_ENABLED_PERMISSION_MODE if use_tools else DEFAULT_PERMISSION_MODE)
    ).strip()
    effort = str(arguments.get("effort") or DEFAULT_EFFORT).strip()
    stream = _bool_arg(arguments, "stream", True)
    safe_mode = _bool_arg(arguments, "safe_mode", False)
    retry = _bool_arg(arguments, "retry", True)
    system_prompt = str(arguments.get("system_prompt") or DEFAULT_SYSTEM_PROMPT).strip()
    if permission_mode not in ALLOWED_PERMISSION_MODES:
        return {
            "content": [{"type": "text", "text": f"unsupported permission_mode: {permission_mode}"}],
            "isError": True,
        }
    if effort not in ALLOWED_EFFORTS:
        return {"content": [{"type": "text", "text": f"unsupported effort: {effort}"}], "isError": True}

    output_format = "stream-json" if stream else "json"
    args = [
        "-p",
        prompt,
        "--output-format",
        output_format,
        "--permission-mode",
        permission_mode,
        "--no-session-persistence",
        "--effort",
        effort,
        "--append-system-prompt",
        system_prompt,
    ]
    if stream:
        args.extend(["--verbose", "--include-partial-messages"])
    if safe_mode:
        args.append("--safe-mode")
    if not use_tools:
        args.extend(["--tools", ""])
    model = str(arguments.get("model") or "").strip()
    if model:
        args.extend(["--model", model])
    try:
        attempts = 2 if retry else 1
        completed = None
        for attempt in range(attempts):
            completed = _run_claude(
                args,
                cwd=str(cwd) if cwd else None,
                timeout=timeout,
                idle_timeout=_effective_idle_timeout(arguments, timeout) if stream else None,
            )
            raw_attempt = (completed.stdout.strip() or completed.stderr.strip())
            if completed.returncode == 0 or raw_attempt or attempt + 1 >= attempts:
                break
            time.sleep(2 if attempt == 0 else 5)
        if completed is None:
            raise RuntimeError("Claude process did not start.")
        raw = completed.stdout.strip() or completed.stderr.strip()
        data = _parse_claude_output(raw, stream)
        data.setdefault("returncode", completed.returncode)
        timed_out = False
    except ClaudeTimeoutExpired as exc:
        raw = (_coerce_text(exc.stdout) or _coerce_text(exc.stderr)).strip()
        data = _parse_claude_output(raw, stream)
        data.update(
            {
                "is_error": True,
                "timed_out": True,
                "timeout_kind": exc.timeout_kind,
                "timeout_sec": timeout,
                "idle_timeout_sec": _effective_idle_timeout(arguments, timeout) if stream else None,
                "returncode": None,
                "stderr": _coerce_text(exc.stderr).strip(),
            }
        )
        timed_out = True
    result_text = str(data.get("result") or raw)
    if timed_out and not result_text:
        timeout_label = data.get("timeout_kind") or "total"
        result_text = (
            f"Claude {timeout_label} timeout expired before producing a final response. "
            "Try a narrower prompt, a higher timeout_sec, or stream=true."
        )
    is_error = bool(data.get("is_error")) or timed_out or int(data.get("returncode") or 0) != 0
    return {
        "content": [{"type": "text", "text": result_text}],
        "structuredContent": data,
        "isError": is_error,
    }


def _tcp_check(host: str, port: int, timeout: float = 5.0) -> dict[str, Any]:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return {"host": host, "port": port, "ok": True}
    except OSError as exc:
        return {"host": host, "port": port, "ok": False, "error": str(exc)}


def _call_diagnostics() -> dict[str, Any]:
    claude_path = ""
    version = ""
    auth = {}
    errors: list[str] = []
    try:
        claude_path = _resolve_claude()
    except Exception as exc:  # noqa: BLE001
        errors.append(str(exc))
    if claude_path:
        try:
            completed = _run_claude(["--version"], timeout=15)
            version = (completed.stdout.strip() or completed.stderr.strip())
        except Exception as exc:  # noqa: BLE001
            errors.append(f"version: {exc}")
        try:
            auth_result = _call_auth_status()
            auth = auth_result.get("structuredContent") or {}
        except Exception as exc:  # noqa: BLE001
            errors.append(f"auth: {exc}")
    structured = {
        "server": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "claudePath": claude_path,
        "claudeVersion": version,
        "auth": auth,
        "apiTcp": _tcp_check("api.anthropic.com", 443),
        "defaults": {
            "timeoutSec": DEFAULT_TIMEOUT_SEC,
            "minimumTimeoutSec": MIN_TIMEOUT_SEC,
            "idleTimeoutSec": DEFAULT_IDLE_TIMEOUT_SEC,
            "permissionMode": DEFAULT_PERMISSION_MODE,
            "permissionModeWhenToolsEnabled": TOOL_ENABLED_PERMISSION_MODE,
            "effort": DEFAULT_EFFORT,
            "stream": True,
            "useTools": False,
        },
        "errors": errors,
    }
    return {
        "content": [{"type": "text", "text": json.dumps(structured, ensure_ascii=False)}],
        "structuredContent": structured,
        "isError": bool(errors),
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
            if name == "claude_diagnostics":
                return _json_response(message_id, _call_diagnostics())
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
