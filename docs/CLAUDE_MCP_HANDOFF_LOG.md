# Claude MCP Handoff Log

## 2026-07-05 12:44 KST - Codex MCP 연결 수정 완료

### 목적

Claude Desktop에서 PC Cafe Launcher 프로젝트를 Codex MCP 상호협의 환경으로 호출할 수 있도록 `codex` / `codex-reply` 도구 연결을 점검하고 수정했다.

### 발견한 문제

- Claude 설정에서 `command`를 `codex`로 두고 `-NoProfile`, `-ExecutionPolicy`, `-File`을 넘기면 Codex가 PowerShell 옵션을 자기 인자로 해석해 `unexpected argument '-N' found` 오류가 발생한다.
- `codex mcp-server`는 stdio 프로토콜로 동작하므로 stdout에 안내문이 섞이면 MCP 연결이 깨질 수 있다.
- 이 PC에서는 PATH의 `codex`가 WindowsApps 별칭 또는 래퍼로 잡힐 수 있어 직접 실행 시 `Access is denied` 또는 조기 종료가 발생할 수 있다.

### 수정한 파일

- `.mcp/claude_desktop_codex.snippet.json`
- `scripts/codex-mcp-server.ps1`
- `docs/MCP_COLLAB_GUIDE.md`
- `outputs/PySidePcCafeLauncher/scripts/codex-launch.ps1`
- `outputs/PySidePcCafeLauncher/scripts/codex-mcp-server.ps1`
- `outputs/PySidePcCafeLauncher/docs/MCP_COLLAB_GUIDE.md`

### 현재 권장 Claude 설정

Claude Desktop의 MCP 설정에서는 `command`를 실제 Codex 네이티브 실행 파일로 두고, `args`에는 `mcp-server`만 넘긴다. 설명용 `"//"` 키는 넣지 않는다.

```json
{
  "mcpServers": {
    "codex": {
      "command": "C:\\Users\\hm\\AppData\\Local\\OpenAI\\Codex\\bin\\ea1c60319a1dcb19\\codex.exe",
      "args": [
        "mcp-server"
      ]
    }
  }
}
```

### 검증 결과

- `codex-launch.ps1 --version` 정상 출력: `codex-cli 0.142.5`
- 실제 Claude 설정 파일을 순수 JSON + BOM 없는 UTF-8로 저장함
- `codex-mcp-server.ps1` PowerShell 문법 확인 통과
- MCP `initialize` 요청 응답 확인
- MCP `tools/list`에서 `codex`, `codex-reply` 노출 확인
- 서버 프로세스가 `tools/list` 이후에도 유지되는 것 확인
- Claude 설정 스니펫 JSON 검증 통과

### Claude가 다음에 확인할 것

- Claude Desktop을 완전히 종료한 뒤 다시 실행한다.
- 새 대화에서 `codex`와 `codex-reply` MCP 도구가 보이는지 확인한다.
- 연결이 실패하면 Claude 로그에서 `unexpected argument '-N' found`가 다시 나오는지 확인한다. 이 오류가 나오면 아직 `command: "codex"` 형태의 오래된 설정이 남아 있는 것이다.

### 운영 메모

- 협의 단계는 `sandbox=read-only`로 시작한다.
- 구현 단계로 전환할 때만 `workspace-write`를 사용한다.
- 작업 폴더는 일반적으로 `C:\Users\hm\Documents\Codex\2026-07-01\new-chat`를 사용한다.
- 앱 코드만 다루는 경우에는 `C:\Users\hm\Documents\Codex\2026-07-01\new-chat\outputs\PySidePcCafeLauncher`를 `cwd`로 사용할 수 있다.

## 2026-07-05 13:05 KST - Codex에서 Claude MCP 호출 설정

### 목적

Codex에서도 Claude Code MCP 서버를 호출할 수 있도록 `~\.codex\config.toml`에 `mcp_servers.claude` 항목을 추가했다.

### 추가한 파일

- `scripts\claude-mcp-server.ps1`

### Codex MCP 서버 설정

Codex 설정 파일:

```text
C:\Users\hm\.codex\config.toml
```

추가된 항목:

```toml
[mcp_servers.claude]
command = 'powershell'
args = ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', 'C:\Users\hm\Documents\Codex\2026-07-01\new-chat\outputs\PySidePcCafeLauncher\scripts\claude-mcp-server.ps1']
startup_timeout_sec = 120
```

### 검증 결과

- Claude Code 실행 파일 확인: `2.1.197 (Claude Code)`
- `claude mcp serve` MCP `initialize` 응답 확인
- `tools/list` 응답에서 Claude Code MCP 도구 노출 확인
- `claude -p`는 현재 `Not logged in · Please run /login`을 반환함

### 남은 확인

- Claude Code 실제 모델 응답이 필요한 도구를 쓰려면 Claude Code 로그인 상태가 필요하다.
- Codex 앱/세션은 MCP 서버 목록을 시작 시 읽으므로, 설정 반영 후 Codex를 재시작해야 `claude` MCP 도구가 보일 수 있다.

## 2026-07-05 13:18 KST - Codex -> Claude MCP 상호작용 테스트

### 결과

- Codex 세션에서 `mcp__claude` 도구 노출 확인.
- `mcp__claude.Read`로 `docs\CLAUDE_MCP_HANDOFF_LOG.md` 읽기 성공.
- `mcp__claude.Grep`로 `docs` 폴더 내 `Codex MCP` 검색 성공.
- `mcp__claude.Agent` 호출은 `Agent type 'general-purpose' not found. Available agents:` 응답을 반환함.

### 해석

- Codex -> Claude MCP 서버의 stdio 연결과 기본 파일 도구 왕복은 정상이다.
- Claude 모델/agent 기반 협업은 Claude Code 로그인 또는 agent 구성 상태를 추가 확인해야 한다.

## 2026-07-05 13:30 KST - Claude Code 인증 상태 점검

### 확인한 내용

- `C:\Users\hm\.codex\config.toml`의 `[mcp_servers.claude.env]`에 `USERPROFILE`, `HOME`, `APPDATA`, `LOCALAPPDATA`, `CLAUDE_CONFIG_DIR`를 명시했다.
- `scripts\claude-mcp-server.ps1`에서도 동일한 환경 변수 기본값을 보강했다.
- `claude auth status` 결과는 여전히 `loggedIn: false`, `authMethod: none`이다.
- `C:\Users\hm\.claude\.claude.json`은 존재하지만, 최상위 키가 설정 메타데이터 중심이며 OAuth/API 인증 토큰은 확인되지 않는다.
- `C:\Users\hm\.claude\backups`에도 인증 토큰을 포함한 백업은 확인되지 않았다.

### 결론

- 현재 문제는 MCP stdio 연결 문제가 아니라 Claude Code CLI 자체가 로그인되어 있지 않은 상태다.
- Claude Desktop 로그인과 Claude Code CLI 로그인은 별도로 보인다.
- 모델 응답/Agent 기반 협업을 쓰려면 `claude auth login` 또는 Claude Code 인터랙티브 `/login`을 먼저 완료해야 한다.

## 2026-07-05 13:37 KST - Claude 로그인 코드 붙여넣기 우회 스크립트 추가

### 추가한 파일

- `scripts\claude-auth-login-from-clipboard.ps1`

### 용도

`claude auth login`의 `Paste code here if prompted >` 프롬프트에서 PowerShell 콘솔 붙여넣기가 되지 않을 때 사용한다.

### 사용법

1. 아래 명령을 실행한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\hm\Documents\Codex\2026-07-01\new-chat\outputs\PySidePcCafeLauncher\scripts\claude-auth-login-from-clipboard.ps1"
```

2. 브라우저에서 Claude 인증을 완료하고 받은 코드를 클립보드에 복사한다.
3. 스크립트 창에서 Enter를 누르면 클립보드 코드가 화면에 출력되지 않고 Claude CLI stdin으로 전달된다.

## 2026-07-05 13:43 KST - 로그인 보조 스크립트 인코딩 보강

### 변경

- `scripts\claude-auth-login-from-clipboard.ps1`에서 콘솔 입출력 인코딩을 UTF-8로 강제했다.
- `chcp 65001`을 적용했다.
- 콘솔 안내 문구를 ASCII/영문 위주로 바꿔 깨짐 가능성을 줄였다.

## 2026-07-05 13:45 KST - Claude Code 로그인 성공 확인

### 결과

- 브라우저에 `Claude Code 설정이 완료되었습니다` 화면이 표시됨.
- `claude auth status` 결과:
  - `loggedIn: true`
  - `authMethod: claude.ai`
  - `subscriptionType: max`
- `claude -p` 모델 응답 테스트 성공.
- `claude mcp serve`의 MCP `initialize` 및 `tools/list` 테스트 성공.

### 남은 확인

- 현재 실행 중인 Codex 세션의 `mcp__claude.Agent`는 여전히 `Agent type ... not found`를 반환함.
- 원인은 Codex 세션이 로그인 전 Claude MCP 서버 상태를 들고 있어서 agent 목록이 갱신되지 않은 것으로 보임.
- Codex 앱/세션을 재시작한 뒤 `mcp__claude.Agent` 모델 기반 상호작용을 다시 테스트한다.

## 2026-07-05 13:50 KST - Codex 재시작 후 Claude MCP 재검증

### 성공

- Codex 재시작 후 `mcp__claude` 도구 네임스페이스 노출 확인.
- `mcp__claude.Glob`로 프로젝트 문서 목록 조회 성공.
- Claude Code CLI 직접 호출(`claude -p`)은 로그인 후 모델 응답 성공.
- `claude auth status`는 `loggedIn: true`, `authMethod: claude.ai`, `subscriptionType: max`.

### 실패/제약

- `mcp__claude.Agent`는 `general-purpose`, 기본값, `Explore` 모두 `Agent type ... not found. Available agents:`를 반환함.
- MCP 서버 연결/파일 도구는 정상이나, Claude MCP의 Agent 도구가 Codex 호스트에 agent registry를 전달하지 못하는 상태로 보임.

### 현재 결론

- Codex -> Claude MCP 기본 도구 왕복은 성공.
- Claude 모델 자체는 CLI 직접 호출로 정상.
- MCP를 통한 Claude 모델/Agent 위임은 추가 원인 분석이 필요하다.

## 2026-07-05 15:00 KST - Claude 직접 호출 MCP 브리지 추가

### 배경

- `claude mcp serve`의 내장 `Agent` 도구는 원시 MCP `tools/call`에서도 `Agent type 'general-purpose' not found. Available agents:`를 반환했다.
- 이는 Codex 호스트 문제가 아니라 Claude MCP 서버의 Agent registry 전달 문제로 판단된다.
- Claude Code CLI의 `claude -p` 모델 응답은 정상 동작한다.

### 추가한 파일

- `scripts\claude-direct-mcp-server.py`

### 제공 도구

- `claude_ask`: 인증된 `claude -p` CLI 경로로 Claude에게 프롬프트를 보낸다.
- `claude_auth_status`: Claude Code 인증 상태를 반환한다.

### 다음 단계

- `C:\Users\hm\.codex\config.toml`에 `[mcp_servers.claude_direct]`를 등록하고 Codex를 재시작하면, Codex에서 `claude_ask` 형태로 Claude 모델 응답을 직접 테스트할 수 있다.

## 2026-07-05 15:20 KST - Codex to Claude retry after Agent SDK note

### What was tested

- Retried `mcp__claude.Agent` from Codex.
- Retried raw MCP `tools/call` against `claude mcp serve`.
- Retested `scripts\claude-direct-mcp-server.py` with a real Unicode prompt built from ASCII `\uXXXX` literals to avoid PowerShell here-string encoding damage.
- Registered the direct bridge in `C:\Users\hm\.codex\config.toml` as `[mcp_servers.claude_direct]`.

### Result

- Built-in Claude MCP `Agent` still fails:
  - `Agent type 'general-purpose' not found. Available agents:`
- Raw `claude mcp serve` exposes 32 tools, including `Agent`, but its Agent registry is still empty in this host path.
- `claude mcp serve --help` only supports `--debug`, `--verbose`, and `--help`; there is no `--agents` injection point for `mcp serve`.
- Direct Claude bridge succeeded:
  - `claude_ask` returned `Claude direct MCP 한글 응답 확인 완료.`
- `python -m py_compile scripts\claude-direct-mcp-server.py` passed.
- `C:\Users\hm\.codex\config.toml` parsed successfully with `tomllib` and now lists:
  - `claude`
  - `claude_direct`
  - `node_repl`

### Important note

The earlier Korean prompt corruption came from the PowerShell here-string test path, not from Claude CLI itself. When Python builds the Korean string from ASCII Unicode literals, `claude -p` receives and answers Korean correctly.

### Next step

Restart Codex so the newly added `claude_direct` MCP server is loaded. After restart, use `tool_search` for `claude_direct` and call `mcp__claude_direct.claude_ask` for the next smoke test.

## 2026-07-05 16:05 KST - claude_direct restart smoke test

### Result after Codex restart

- `tool_search` found `mcp__claude_direct`.
- `mcp__claude_direct.claude_auth_status` returned logged-in status.
- `mcp__claude_direct.claude_ask` returned `Not logged in · Please run /login`.

### Cause

- `claude_auth_status` called Claude directly from Python and used the authenticated environment.
- `claude_ask` still launched Claude through an extra PowerShell child process. In this path Claude Code lost the authentication context and reported `Not logged in`.

### Fix applied

- Updated `scripts\claude-direct-mcp-server.py`.
- Removed the extra PowerShell/EncodedCommand wrapper from `claude_ask`.
- `claude_ask` now calls Claude Code directly through Python subprocess, matching the working `claude_auth_status` path.
- `python -m py_compile scripts\claude-direct-mcp-server.py` passed.

### Current state

- The already-running `claude_direct` MCP server was still using the old code.
- The stale MCP server process was stopped to force reload, but the current Codex session kept a closed transport and could not reconnect in-place.

### Next step

Restart Codex once more. After restart, run:

- `tool_search`: `claude_direct claude_ask`
- `mcp__claude_direct.claude_auth_status`
- `mcp__claude_direct.claude_ask`

Expected result: auth status is logged in, and `claude_ask` returns a normal Claude response instead of `Not logged in`.

## 2026-07-05 23:50 KST - Claude subagent detection probe

### User request

The user said Claude has dispatched subagents for parallel work and asked whether those agents are visible through the MCP server.

### MCP checks

- `mcp__claude.TaskList` returned:
  - `{"tasks":[]}`
- `mcp__claude.Agent` with default behavior returned:
  - `Agent type 'general-purpose' not found. Available agents:`
- `mcp__claude.Agent` with `subagent_type: "default"` returned:
  - `Agent type 'default' not found. Available agents:`

### Claude CLI checks

- `claude agents --json --all` returned:
  - `[]`
- `claude agents list` is not a valid syntax for this CLI version; the correct listing form is `claude agents --json`.

### Local storage observation

- Local Claude Desktop storage contains agent-mode session artifacts under:
  - `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\local-agent-mode-sessions`
- Count observed:
  - `309` files
- Latest observed file:
  - `df8536de-6371-4140-8323-45f383669d7b.jsonl`

### Conclusion

Claude Desktop/Code has local agent-mode session artifacts, but the current `claude mcp serve` instance does not expose them through MCP `TaskList`, `Agent`, or CLI `claude agents --json --all`.

Practical implication: Codex cannot currently address those Claude-dispatched subagents through `mcp__claude.SendMessage` or `mcp__claude.Agent`; they are not visible as active MCP teammates in this bridge.

## 2026-07-05 23:59 KST - CODEX_HANDOFF_BRIEF follow-up

### Handoff file

Read:

- `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\local-agent-mode-sessions\b4ed2ac3-58e8-437a-a330-6156801841bd\a93bf639-a3a9-4a8a-97b7-ffa30ab75af3\local_3f1675d5-2c84-47b3-9a0d-b1280b26ac5e\outputs\CODEX_HANDOFF_BRIEF.md`

Initial read used the wrong encoding and produced mojibake. Re-read with UTF-8 successfully.

### Smoke test requested by the brief

- `tool_search` found `mcp__claude_direct`.
- `mcp__claude_direct.claude_auth_status` returned:
  - `loggedIn: false`
  - `authMethod: none`
- `mcp__claude_direct.claude_ask` returned:
  - `Not logged in · Please run /login`
- Direct shell call to Claude Code also returned:
  - `loggedIn: false`

### Current conclusion

The current blocker is not `claude_direct` code loading. Claude Code CLI is logged out in the local environment used by both shell and MCP.

### Action taken

Launched the existing login helper:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\hm\Documents\Codex\2026-07-01\new-chat\outputs\PySidePcCafeLauncher\scripts\claude-auth-login-from-clipboard.ps1"
```

After the user completes the login flow, rerun:

1. `mcp__claude_direct.claude_auth_status`
2. `mcp__claude_direct.claude_ask`

Expected result after successful login: `loggedIn: true`, and `claude_ask` returns a normal response instead of `Not logged in`.

## 2026-07-06 00:03 KST - claude_direct smoke test success

### Login recovery

The user completed the browser login flow and saw the Claude Code setup completion page.

### Verification

- Direct shell `claude auth status`:
  - `loggedIn: true`
  - `authMethod: claude.ai`
  - `subscriptionType: max`
- `mcp__claude_direct.claude_auth_status`:
  - `loggedIn: true`
  - `authMethod: claude.ai`
  - `subscriptionType: max`
- `mcp__claude_direct.claude_ask` with Korean smoke prompt:
  - succeeded
  - returned a normal Korean response
  - did not return `Not logged in`

### Final collaboration model

Use route A from `CODEX_HANDOFF_BRIEF.md`:

- Orchestration and parallel subagent work: Codex side.
- Claude MCP `mcp__claude`: use as individual tools only where useful.
- Claude model judgement/review: use `mcp__claude_direct.claude_ask` as a single-prompt bridge.
- Do not rely on `mcp__claude.Agent` or `TaskList` for hierarchical delegation until upstream Claude Code MCP serve exposes a non-empty agent registry.

## 2026-07-06 00:12 KST - User granted Codex primary project authority

### User instruction

The user granted Codex full practical authority for project execution and asked Codex to consult Claude before and after practical work to find the best direction.

### Claude consultation

Codex consulted Claude in English through `mcp__claude_direct.claude_ask`. Claude recommended:

- Codex is the primary implementer and owns coding, file changes, builds, and execution.
- Claude is an advisory reviewer only.
- Before substantial work, Codex should send Claude the goal, scope, constraints, and validation plan.
- After implementation, Codex should send Claude the diff and validation results for review.
- Trivial fixes may skip pre-review.
- Claude approval is advisory, not a merge gate; Codex owns the final call.

### Documentation updated

- `AGENTS.md`
- `CLAUDE.md`
- `outputs\PySidePcCafeLauncher\AGENTS.md`
- `outputs\PySidePcCafeLauncher\CLAUDE.md`

## 2026-07-06 05:30 KST - Release channels and signing gate groundwork

### User instruction

The user skipped priority 4 because operator deployment/backup is not needed for their use case, and asked Codex to proceed directly with priority 5: code signing and release channels.

### Claude consultation

Codex consulted Claude in English before and after implementation. Claude agreed with the direction and flagged three important release risks:

- Sign executable payloads and setup EXEs before zipping; signing a ZIP does not sign embedded executables.
- Do not let an unsigned production release pass a release gate silently.
- Avoid hardcoded auxiliary pack versions in manifest generation.

Codex addressed the signing order and release-gate checks. The PFX password path remains documented as an operational caution because `signtool /p` receives the password from an environment variable but still passes it to `signtool`.

### Implemented

- `work\installer\PcCafeLauncherSetup.iss` supports stable/beta Inno defines for AppId, display name, install directory, registry key, output folder, and `ReleaseChannel`.
- `work\build_standard_installer.ps1` accepts `-Version`, `-Channel stable|beta`, `-Sign`, and `-SkipMissingSigningCertificate`.
- `-Sign` now signs the payload launcher EXE before Inno packaging and signs the compiled setup EXE after Inno packaging.
- `work\sign_release_artifacts.ps1` provides optional SHA256/timestamped Authenticode signing through `signtool`.
- `work\create_release_manifest.ps1` generates `pc-cafe-launcher-release-manifest/v1`, records SHA256/size/channel/tag/signature state, inspects embedded ZIP executables, and now discovers the latest color skin profile pack dynamically.
- `work\verify_release_manifest.ps1` verifies schema, channel naming, hashes, sizes, blocked user data, and adds `-ReleaseGate` for signed-release enforcement.
- `outputs\PySidePcCafeLauncher\docs\RELEASE_CHANNELS.md` documents stable/beta policy, signing order, manifest generation, release gates, and current unsigned state.

### Validation

- PowerShell parser checks passed for build/sign/manifest/verify scripts.
- `main.py` AST check passed.
- Unsigned development manifest verification passed without `-ReleaseGate`.
- `-ReleaseGate` correctly blocked the current unsigned release manifest.
- Stable installer build smoke passed with `-Sign -SkipMissingSigningCertificate`.

### Packaging note

This was release process groundwork, not a requested package rebuild. The current GitHub release asset remains the previously packaged `v0.1.11`; these script/doc changes will be included in the next requested or automated packaging cycle.

## 2026-07-06 03:10 KST - Skin pack metadata standardization and SkinForge export alignment

### User instruction

The user prioritized skin ecosystem standardization because a derivative skin editor is being developed. The user also wanted the SkinForge editor project to receive suitable companion updates, in a project-merge-like direction.

### Claude consultation

Codex requested an English pre-implementation review from Claude. Claude agreed with the additive v1 contract and recommended these guardrails:

- Keep the existing `schema` strings as the schema-version axis.
- Use `version` for skin pack content version and `compatibility.launcher.minVersion/maxVersion` for launcher compatibility.
- Preserve legacy bundles that only contain `schema`, `name`, and `settings`.
- Reject wrong schema strings, unsafe paths, malformed semver fields, and inconsistent `patch.path` / `settings.patch_file`.
- Treat JSON Schema as documentation/tooling, not as a runtime dependency.

### Implemented in the launcher project

- Added `SKIN_PATCH_SCHEMA` to `main.py`; patch files with a mismatched explicit schema are ignored while schema-less legacy patches still load.
- Added `outputs\PySidePcCafeLauncher\docs\SKIN_PACK_SPEC.md`.
- Added `outputs\PySidePcCafeLauncher\docs\skin_pack_schema_v1.json`.
- Strengthened `work\skin_installer\MechaLobbyBlueSkinSetup.py` validation:
  - bundle/patch schema constants
  - strict `1.0.0` style version parsing
  - launcher compatibility checks
  - safe `skins/`-only path references
  - `patch.path` and `settings.patch_file` consistency
  - `assets.files`, `required`, and `optional` validation
  - optional manifest assets may be absent when not referenced by the patch itself
- Updated skin generator scripts to emit v1 metadata:
  - `work\create_windows_bloom_blue_skin.py`
  - `work\create_stellar_command_skin.py`
  - `work\create_color_skin_profile_pack.py`
- Updated Skin Installer payload manifest and Mecha Lobby Blue patch metadata.

### Implemented in SkinForge

- Updated `src\App.jsx` export to include:
  - `schema`
  - `version`
  - `compatibility`
  - `createdBy`
  - `patch.path` / `patch.schema`
  - `assets.files`, `assets.required`, `assets.optional`
- Updated `src\App.jsx` import to read both legacy `settings.patch_file` and new `patch.path`, plus `manifest.assets.files`.
- Added default skin `version` and `compatibility` in `src\defaultSkin.js`.

### Claude post-review

Claude found no blockers. It flagged one non-blocking compatibility risk: optional manifest assets were initially validated as required if listed in `assets.files`. Codex corrected that behavior so `assets.required` determines manifest-level required file checks, while patch-referenced assets remain required because the launcher will use them.

### Validation

- `python -m py_compile` passed for:
  - `outputs\PySidePcCafeLauncher\main.py`
  - `work\skin_installer\MechaLobbyBlueSkinSetup.py`
  - `work\create_windows_bloom_blue_skin.py`
  - `work\create_stellar_command_skin.py`
  - `work\create_color_skin_profile_pack.py`
- JSON parsing passed for:
  - `outputs\PySidePcCafeLauncher\docs\skin_pack_schema_v1.json`
  - `work\skin_installer\payload\skin_manifest.json`
  - `work\skin_installer\payload\skins\patches\mecha_lobby_blue_patch.json`
- Temporary ZIP built from Skin Installer payload validates.
- Existing legacy `outputs\Color_Skin_Profile_Pack_v0.1.zip` validates.
- Smoke ZIP with an optional missing manifest-only asset validates.
- SkinForge `pnpm run build` passed.

### Notes

- No launcher user data files were modified.
- No packaging was performed for this change.

## 2026-07-06 - Schema versioning for launcher data

### User instruction

The user approved starting from item 1 of the forward plan: settings/data schema versioning and migration.

### Claude consultation

Codex consulted Claude in English before implementation. Claude agreed with the proposed low-risk design and highlighted one key data-loss risk: if a future app-list schema loads as empty, a later save must not overwrite the original file.

### Implemented in `main.py`

- Added `schemaVersion` constants for app-list and skin-settings JSON.
- Added legacy app-list loading support and v1 app-list envelope saving: `{ "schemaVersion": 1, "items": [...] }`.
- Added a future-schema save guard for app-list data so unsupported newer files are not overwritten.
- Kept skin settings as the existing flat JSON object and injected `schemaVersion` during save only.

### Claude post-review

Claude reported no blocking issues. It verified legacy list migration, skin `schemaVersion` injection, and the unsupported future-schema save guard.

### Validation

- `ast.parse` on `main.py`: passed.
- `python -m py_compile outputs\PySidePcCafeLauncher\main.py`: passed.
- Temporary-file migration smoke test for legacy app list, v1 envelope, future schema save blocking, and skin settings: passed.
- Offscreen Qt window smoke with temporary app/skin files, Korean-to-English switch, easy/advanced resizing, icon-only toggle, and image background skin: passed.
- User data files (`launcher_apps.json`, `launcher_skin.json`, `skins`) were not modified.

## 2026-07-06 - Lightweight cache cap hygiene

### User instruction

The user approved item 2, noting that the launcher is lightweight enough that the work is not critical, but still useful.

### Claude consultation

Codex consulted Claude in English before implementation. Claude identified long-lived icon cache growth as the only practical risk and recommended a small FIFO cache cap rather than a broader performance refactor.

### Implemented in `main.py`

- Added explicit cache size limits for item icons, generated button icons, button asset icons, and fallback icons.
- Added `store_capped_cache` to insert cache entries and evict the oldest entries once a limit is exceeded.
- Routed `icon_cache`, `asset_button_icon_cache`, `generated_button_icon_cache`, and `fallback_icon_cache` insertions through the capped helper.

### Claude post-review

Claude reported no blocking issues. It confirmed that all targeted cache insertion sites use the capped helper, the cache keys remain hashable, and evicting Qt `QIcon` values does not create lifetime issues.

### Validation

- `ast.parse` on `main.py`: passed.
- `python -m py_compile outputs\PySidePcCafeLauncher\main.py`: passed.
- Offscreen Qt smoke with temporary app/skin files confirmed `icon_cache` stays at or below 512 entries.
- Offscreen Qt smoke confirmed generated button and asset button icon caches stay at or below 256 entries.
- User data files (`launcher_apps.json`, `launcher_skin.json`, `skins`) were not modified.

## 2026-07-06 03:08 KST - Icon-only launcher mode

### User instruction

The user asked for a mode that shows only the shortcut icon panel and makes the launcher usable strictly for launching shortcuts. The user also clarified that Codex may freely consult Claude or subagents without being explicitly prompted.

### Claude consultation

Codex consulted Claude in English before implementation. Claude recommended implementing icon-only as an orthogonal mode rather than replacing Easy/Advanced mode:

- Keep the custom title bar visible so the frameless window still has close/restore affordances.
- Hide the side toolbar, detail panel, compact action bar, status bar, and add tile.
- Disable drag-and-drop adding and favorite badge toggling.
- Preserve double-click launching, Steam/favorite badges, scroll behavior, and tooltips.
- Provide exit paths through a title-bar restore button, Esc, and the context menu.
- Persist the mode in `SkinSettings.icon_only`, while allowing `--icon-only` startup without saving.

### Implemented in `main.py`

- Added `SkinSettings.icon_only` with tolerant boolean loading.
- Added an edit-menu `Icon-only mode` toggle and a title-bar restore button visible only in icon-only mode.
- Added `MainWindow.apply_icon_only_mode()` to hide non-launch controls, remember/restore prior window size, and preserve fixed-size skin behavior.
- Added Esc exit handling and icon-only context menus that expose only `Run` and `Normal screen`.
- Updated the icon list so icon-only mode hides the add tile and suppresses favorite-toggle hints.
- Guarded list/root drag-and-drop paths and favorite-badge click handling while icon-only mode is active.
- Added Enter/Space launch behavior for the selected item in icon-only mode.
- Added a palette-based generated icon for the icon-only menu action.
- Added `--icon-only` command-line support that does not write `launcher_skin.json`.

### Claude post-review

Claude found no blocking issues. It confirmed drag/drop disabling, favorite-toggle blocking, add-tile hiding, restore paths, persistence, and command-line behavior. Claude noted keyboard launch as a minor UX gap; Codex addressed it by launching the selected item on Enter/Space in icon-only mode.

### Validation

- `ast.parse` on `main.py`: passed.
- `python -m py_compile outputs\PySidePcCafeLauncher\main.py`: passed.
- Offscreen Qt smoke with a temporary in-memory item list: passed.
  - Verified side toolbar, detail panel, compact action bar, and status bar are hidden.
  - Verified add tile is hidden.
  - Verified drag/drop is disabled and restored on exit.
  - Verified Enter launches the selected item in icon-only mode.
  - Verified normal UI controls are restored on exit.
- Visual smoke image generated at `outputs\visual_smoke\icon_only_mode.png`.
- User data files (`launcher_apps.json`, `launcher_skin.json`, `skins`) were not modified by tests.

## 2026-07-06 00:22 KST - Codex completed T1-T4 review follow-up batch

### Scope

Codex implemented the currently agreed T1-T4 batch locally in `outputs\PySidePcCafeLauncher\main.py` because all changes touched the same file. Claude was used for advisory review before and after implementation.

### Implemented

- T1: hardened `LauncherStore` load/save by backing up corrupt JSON and writing app lists through a same-directory temporary file plus atomic replace.
- T2: added constrained path resolution helpers, blocked relative skin asset escapes, preserved user-selected absolute background images, and hardened `open_location` error handling.
- T3: made `SkinSettings.load` recover per field so one bad setting no longer resets the entire skin profile.
- T4: fixed Steam process/login edge cases, removed a dead category status branch, and fixed `.lnk` browse handling so manual-path state resets consistently.

### Claude post-review

Claude initially flagged one blocking issue around `explorer.exe /select` quoting. Codex changed the call to a single `explorer.exe /select,"..."` command string with `shell=False`. Claude then reported no remaining blocker for the T1-T4 batch.

### Validation

- `ast.parse` on `main.py`: passed.
- Targeted temporary-folder checks for atomic save, corrupt JSON backup, resilient skin loading, and relative skin path escape rejection: passed.
- User data files (`launcher_apps.json`, `launcher_skin.json`, `skins`) were not modified.

### Deferred

- T5-T6 larger refactors remain deferred until the next scoped batch.

## 2026-07-06 01:34 KST - Atmosphere refresh delegated to Claude, applied by Codex

### User instruction

The user asked to change the program atmosphere while preserving the current launcher frame, icons, and UI/UX structure. The user preferred Claude to handle the practical design-oriented work.

### Collaboration result

Codex delegated the implementation request to Claude in English through `mcp__claude_direct.claude_ask`. Claude could not write `main.py` directly because write permission was not granted in its harness, so it returned a precise implementation patch. Codex applied that patch manually and requested a Claude post-review.

### Implemented in `main.py`

- Refreshed the default `Arcade Dark` palette with a deeper base, clearer elevated panels, and a brighter arcade-green accent.
- Synced the default `SkinSettings.accent` value with the refreshed `Arcade Dark` accent.
- Added the `shade()` helper for Qt-safe hex color lightening/darkening.
- Added subtle non-image button gradients and pressed-state feedback while preserving image-button skin overrides.
- Added subtle non-image detail/list panel gradients while preserving image-background behavior.
- Refined icon-grid selected/hover feedback with a clearer accent ring and softer hover fill.

### Claude post-review

Claude found no blockers. It specifically checked syntax/runtime risk, Qt QSS gradient compatibility, `selection_border` availability, delegate painting, and image-skin compatibility. Claude suggested removing one unused `button_bg` variable, which Codex removed.

### Validation

- `python -m py_compile main.py`: passed.
- Runtime visual smoke screenshots generated successfully:
  - `outputs\visual_smoke\default_arcade_dark.png`
  - `outputs\visual_smoke\image_skin_windows_bloom.png`
- User data files (`launcher_apps.json`, `launcher_skin.json`, `skins`) were not modified.

### Active protocol

- Codex leads practical project work.
- Claude is used for English-language pre/post advisory review through `mcp__claude_direct.claude_ask`.
- User-facing reports remain Korean.
- `mcp__claude.Agent`/`TaskList` remain out of scope for hierarchical delegation because the Agent registry is empty.

## 2026-07-06 00:18 KST - Protocol update: optional Claude implementation delegation

### User instruction

The user adjusted the practical operation policy: if Claude practical work is judged more efficient, Codex and Claude may mutually agree to delegate practical implementation work to Claude.

### Claude consultation

Codex consulted Claude in English. Claude agreed with this revised protocol:

- Codex retains practical ownership and final responsibility.
- Claude remains advisory by default.
- Claude may perform actual implementation when Codex and Claude agree it is more efficient.
- Do not let Codex and Claude edit the same file concurrently.
- Before delegation, define goal, scope, constraints, and validation criteria.
- Codex consolidates results and reports to the user in Korean.

### Current T1-T4 application

The current review-follow-up tasks all edit `main.py`, so Codex will implement them locally to avoid same-file conflicts. Claude will be used for post-implementation review.

### Documentation updated

- `AGENTS.md`
- `CLAUDE.md`
- `outputs\PySidePcCafeLauncher\AGENTS.md`
- `outputs\PySidePcCafeLauncher\CLAUDE.md`

## 2026-07-06 07:45 KST - Claude session handoff: mode-toggle resize animation + v0.1.13 release

### Summary

At the user's direct request in a Claude (Cowork) session, Claude implemented one feature and reproduced the documented packaging flow through a GitHub release. Codex owns the project again from here.

### Feature implemented (main.py, design pre-agreed with Codex via MCP)

- QtCore imports gained `QEasingCurve`, `QPropertyAnimation`.
- New `self._resize_animation` attribute; helpers `_stop_window_resize_animation` and `_animate_window_resize` (200ms, OutCubic, single reused animation object).
- `resize_for_detail_panel` gained `animate: bool = False`; while an animation is running, the new target is based on the running animation's `endValue()` so rapid toggles land exactly.
- `apply_detail_panel_visibility` gained an `animate` passthrough; `toggle_detail_panel` passes `animate=True`.
- Startup, icon-only, fixed-size skins, maximized, and fullscreen paths remain instant.
- Verified: ast.parse + py_compile passed. NOT yet manually smoke-tested in the GUI (Easy/Advanced toggle, KO/EN, rapid toggling, at least one skin) - recommended follow-up.

### Release v0.1.13 stable (per docs/PACKAGING_WORKFLOW_FOR_CLAUDE.md)

- v0.1.12 had already been released earlier the same morning and did not contain the animation, so the next patch version was used per section 4.
- Pipeline: repo commit -> AST/py_compile -> PyInstaller EXE -> Inno Setup installer (unsigned) -> main ZIP with SHA256SUMS -> manifest -> verify (no ReleaseGate) -> EXE smoke test -> `gh release create v0.1.13` with 4 assets -> desktop copy -> old-artifact cleanup (8 items, ~236 MB) -> Package_Changes.txt updated.
- Release URL: https://github.com/chinnam97/PcCafeLauncher-project/releases/tag/v0.1.13
- Full step log: `outputs\PySidePcCafeLauncher\RELEASE_LOG_v0.1.13.md`.

### Operational note: MCP bridge timeout workaround

The Claude->Codex MCP bridge times out after ~45s and the timeout kills the Codex session, so long-running work cannot be driven through a single MCP call. Workaround used: Claude writes a deterministic PowerShell runner, then a minimal MCP call has Codex detach it with `Start-Process` (survives the bridge). Reusable pattern: `outputs\PySidePcCafeLauncher\run_release_v0.1.13.ps1`.

### Cleanup candidates / uncommitted state

- Temp helper files left untracked in the repo root: `RELEASE_TASK_v0.1.12.md`, `launch_release_v0.1.12.ps1`, `RELEASE_EXEC_v0.1.12.out.log`, `RELEASE_LOG_v0.1.12.md` (aborted v0.1.12 duplicate attempt - superseded), `RELEASE_LOG_v0.1.13.md`, `run_release_v0.1.13.ps1`. Keep or delete at Codex's discretion.
- This handoff-log update and `work\release_notes_v0.1.13.md` / `work\github_release_notes_v0.1.13.md` are uncommitted; commit as appropriate.
- The release commit "Add easy/advanced mode window resize animation and update collaboration docs" is on `main` in `outputs\PySidePcCafeLauncher`.

## 2026-07-06 23:15 KST - Codex refined Easy/Advanced resize animation

### User instruction

The user asked Codex to make the Claude-added animation feel more natural. The handoff log from Claude identified the Easy/Advanced window resize animation as the relevant area and noted that GUI smoke testing was still recommended.

### Claude consultation

Codex consulted Claude in English before editing. Claude identified the main visual issue: the detail panel visibility flipped before the window resize animation, causing a pop/clip feel. Claude recommended sequencing visibility with the animation finish and using a smoother easing curve. After implementation, Claude reviewed the diff and suggested grouping the window and panel-width animations to avoid duration-only sync risk. Codex applied that follow-up.

### Implemented in `main.py`

- Added `DETAIL_MODE_ANIMATION_MS = 240`.
- Added a `QParallelAnimationGroup` for Easy/Advanced transitions so the window size and detail-panel width finish together.
- Animated `detail_panel.maximumWidth` between `0` and the active skin detail width during mode changes.
- Kept the compact action bar hidden during the transition and applied final compact/detail visibility only when the animation group finishes.
- Restored the detail panel fixed width after each transition.
- Preserved existing early returns for icon-only, fixed-size image skins, maximized, and fullscreen states.
- Added handling for the rare equal-window-size case so the detail panel can still animate even when the outer window size is unchanged.

### Validation

- `ast.parse` on `main.py`: passed.
- `python -m py_compile main.py`: passed.
- Offscreen collapse/expand animation smoke: passed.
- Offscreen rapid retarget toggle smoke: passed.

### Remaining note

No blocker-level issues were found by Claude after the grouped-animation change. A real on-screen visual check is still useful for subjective timing/feel on the user's display and DPI settings.

### Follow-up refinement

The user then requested a cleaner reveal sequence:

- When switching to Advanced, the detail panel should appear only after the window resize animation finishes.
- When switching to Easy, the compact quick-action bar should also appear only after the resize animation finishes.
- Codex changed the transition so both target widgets are hidden during the window-size animation, then the target widget appears after completion.
- Added a short `MODE_REVEAL_ANIMATION_MS = 140` fade-in for the final detail panel or compact action bar. This uses Qt opacity animation, not additional image assets, so package size impact should be negligible.

Additional validation:

- `ast.parse` on `main.py`: passed.
- `python -m py_compile main.py`: passed.
- Offscreen collapse/expand reveal smoke: passed.
- Offscreen rapid retarget reveal smoke: passed.

### Icon panel lock refinement

The user then noticed that shortcut icons still moved during the window-size transition because the icon grid/list panel was resizing every animation frame. Codex added a transition-time lock for `list_widget` width:

- `_freeze_icon_panel_width()` records the original min/max width and sets both to the current list width.
- `_unfreeze_icon_panel_width()` restores the original min/max width when the transition finishes or is stopped.
- The lock is applied when an animated Easy/Advanced resize begins and is preserved across rapid retargets so it does not capture a transient width.
- The transition duration was increased from `240ms` to `320ms` to make the resize feel closer to a smooth 60fps-class transition while keeping the UI responsive.

Additional validation:

- `ast.parse` on `main.py`: passed.
- `python -m py_compile main.py`: passed.
- Offscreen icon panel width lock smoke: passed.
- Offscreen rapid toggle icon lock smoke: passed.

## 2026-07-07 KST - Codex locked icon panel position during mode transition

### User instruction

The user noticed that the icon panel still shifted horizontally during the Easy/Advanced resize animation and asked for its position to remain fixed during the transition.

The user also updated the collaboration policy: project-related user requests should be forwarded to Claude as context by default, then Codex should decide whether to keep the work local, delegate to Claude, or split it with available sub-agents based on efficiency. If Claude is unavailable or slow, Codex should record that and continue without blocking.

### Claude consultation

Codex attempted to consult Claude in English before editing, but the direct Claude CLI call timed out after 180 seconds. Per the updated policy, Codex proceeded locally and recorded the timeout.
Codex also attempted a post-implementation Claude review after validation, but that direct Claude CLI call timed out after 60 seconds. No Claude review findings were received for this change.

### Implemented in `main.py`

- Stored the icon-grid container as `self.main_panel` so the transition lock can control the parent layout frame, not only the `list_widget`.
- Expanded `_freeze_icon_panel_width()` to lock both:
  - `list_widget` min/max width
  - `main_panel` min/max width
- Added a temporary root-layout alignment lock for `main_panel`:
  - During animation: `AlignLeft | AlignTop`
  - After animation or stop: restore the original layout alignment
- This prevents `QHBoxLayout` from centering or shifting the fixed-width main panel while the window width changes.

### Collaboration docs updated

- `AGENTS.md`
- `CLAUDE.md`
- `outputs\PySidePcCafeLauncher\AGENTS.md`
- `outputs\PySidePcCafeLauncher\CLAUDE.md`

The docs now state that Codex mirrors project requests to Claude, evaluates division of labor, may use sub-agents for low-conflict independent work, and continues safely if Claude calls time out.

### Validation

- `ast.parse` on `main.py`: passed.
- `python -m py_compile main.py`: passed.
- Offscreen Easy->Advanced and Advanced->Easy geometry smoke: passed.
  - Mid-animation `mainPanel` x/y/width remained fixed.
  - Mid-animation `list_widget` x/y/width remained fixed.
  - Width and alignment locks restored after completion.
- Offscreen rapid retarget geometry smoke: passed.
  - Mid-animation collapse->expand retarget kept `mainPanel` and `list_widget` geometry fixed.
  - Width and alignment locks restored after the retargeted animation completed.

## 2026-07-07 KST - Policy update: Claude leads practical work for direct-to-Claude requests

### User instruction

The user instructed that when project-related requests come directly to Claude (e.g., Claude Cowork sessions), the flow should mirror the Codex-side rule, and additionally that Claude OWNS the practical work (implementation/execution) in that case. Codex remains lead for everything routed through Codex.

### Codex consultation

Claude consulted Codex via MCP before editing. Codex agreed with two wording suggestions (make "the same way" explicit as "symmetric to the Codex-led procedure in section 6"; note the handoff log is created if missing), and confirmed no objection to the strengthened Claude-owns-practical-work rule.

### Documentation updated (by Claude)

- `AGENTS.md` (workspace root): new bullet in the operating rules.
- `CLAUDE.md` (workspace root): intro sentence + new item 8 in the basic flow.
- `outputs\PySidePcCafeLauncher\AGENTS.md`: new paragraph in section 6 intro.
- `outputs\PySidePcCafeLauncher\CLAUDE.md`: role paragraph sentence + new item 8 in the standard flow.

### New rule summary

For direct-to-Claude user requests: Claude leads implementation/execution; Claude relays key context to Codex in English for pre/post consultation symmetric to the Codex-led procedure; Claude decides sub-agent usage by task nature; if a Codex call fails or stalls, Claude records the cause and proceeds within reason; results are recorded in this handoff log (created if missing) so Codex can take over. Same-file no-concurrent-edit and user-data protection rules apply unchanged.

## 2026-07-07 KST - Claude delivered the missed post-review of the mode-transition animation

### Background

Codex's last two animation changes (grouped window+panel transition, reveal fade, icon panel width/alignment locks) could not get a Claude review at the time because direct Claude CLI calls timed out. The user asked Claude to perform the review directly and fix anything found.

### Review result (Claude)

Reviewed the full uncommitted main.py diff. Sound: QParallelAnimationGroup ownership and deleteLater cleanup; mid-animation retarget based on the running size animation's endValue; freeze/unfreeze pairing preserved across retargets; alignment lock is safe because main_panel expands via its child layout, so alignmentRect does not collapse it to sizeHint; reveal fade cleanup restores opacity and clears the graphics effect.

One defect found and fixed by Claude:

- `apply_icon_only_mode` did not stop an in-flight Easy/Advanced transition. If icon-only mode activated during the 320ms animation, the pending `finished` callback would re-show the detail panel while icon-only was active, and the icon panel width/alignment locks would leak.
- Fix: call `self._stop_window_resize_animation()` at the top of `apply_icon_only_mode` (with explanatory comment). The stop path restores the detail panel fixed width and unfreezes the icon panel locks; it is a no-op when nothing is running.

### Validation

- `ast.parse` on `main.py`: passed (run by Codex on the machine).
- `py_compile` failed only with a `__pycache__` write PermissionError in the read-only sandbox; not a code issue.
- Codex acknowledged the fix via MCP.

### Remaining note

An on-screen visual check of the icon-only edge case (toggle mode, then immediately enable icon-only within ~320ms) is still worth a quick manual look, though the timing window is hard to hit by hand.

## 2026-07-09 KST - User guide PDF content refresh

### Request

The user asked Codex to refine the PC Cafe Launcher Korean user guide PDF in consultation with Claude, then specifically asked to delegate the wording/content cleanup to Claude.

### Claude delegation

Codex first asked Claude for advisory structure/content guidance. Claude recommended a compact guide, a title+TOC first page, numbered install steps, tables for UI concepts, warnings for Steam/image skin/uninstall caveats, and consistent terminology.

Codex rewrote `work/create_user_guide_pdf.py` accordingly, then delegated wording/content revision of that same script to Claude with edit permission. Claude updated the Korean guide text around install/run, mode descriptions, favorites, Steam, skin, and uninstall sections.

### Codex final polish

Codex regenerated and visually reviewed the PDF. Two source screenshots (`launcher_icon_only.png` and `steam_import_loading_overlay_small.png`) contained square placeholder text in the captured UI, so Codex removed those screenshots from the PDF flow and replaced the icon-only-mode material with a clean note box. The Steam workflow remains explained by the table and warning box.

Codex also updated the duplicate-launch note to match the current user-facing behavior: when the launcher is already running, the guide now says the "'이미 런처를 실행 중입니다'" notice appears and the existing window is brought forward.

### Output and validation

- Generated PDF: `outputs\PcCafeLauncher_User_Guide_KO.pdf`
- Installer payload copy: `work\installer\payload\PcCafeLauncher_User_Guide_KO.pdf`
- Generator: `work\create_user_guide_pdf.py`
- `python -m py_compile work\create_user_guide_pdf.py`: passed.
- PDF regenerated successfully.
- `pypdf` extraction confirmed 6 pages with readable Korean text.
- Poppler rendered all 6 pages to PNG under `work\tmp\pdf_user_guide_render_20260709_final2`.
- Visual checks confirmed no clipping/overlap on the inspected final pages and removed the two broken-text screenshot artifacts.

No packaging or GitHub release upload was performed for this documentation-only update.

## 2026-07-09 KST - SkinForge editor project merged into launcher workspace

### Request

The user decided to manage the UI skin editor project from this PC Cafe Launcher workspace going forward.

### Source and destination

- Source project: `C:\Users\hm\Documents\Codex\2026-07-05\019f1b8b-89a1-7682-8dc6-d1807f8d6923\outputs\skinforge-tool`
- New workspace path: `outputs\SkinForgeEditor`

### Claude consultation

Codex asked Claude for a merge-plan review before copying. Claude recommended `outputs\SkinForgeEditor` as the destination, keeping SkinForge's own `.gitignore`, excluding generated artifacts, and making the root `AGENTS.md` / `CLAUDE.md` authoritative over nested SkinForge instruction files.

### Merge action

Codex copied the SkinForge source into `outputs\SkinForgeEditor`, excluding generated or local-only artifacts:

- Excluded directories: `.git`, `dist`, `release`, `node_modules`, `.portable-staging`
- Excluded files: QA screenshots, Vite logs, PID files, generic log files

Copied source includes `src`, `public`, `docs`, `electron`, `scripts`, `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `README.md`, `.gitignore`, `AGENTS.md`, and `CLAUDE.md`.

### Documentation updates

- Root `AGENTS.md` now describes the combined PC Cafe Launcher + SkinForge workspace.
- Root `CLAUDE.md` now includes SkinForge cwd and validation commands.
- `outputs\SkinForgeEditor\AGENTS.md` and `outputs\SkinForgeEditor\CLAUDE.md` now explicitly defer collaboration and protected-file policy to the workspace root rules.

### Validation

- Verified the copied tree does not contain `.git`, `dist`, `release`, `node_modules`, `.portable-staging`, QA screenshots, logs, or PID files.
- No package install, package build, launcher packaging, or GitHub release upload was performed for this merge-only step.

## 2026-07-09 KST - SkinForge product direction and launcher compatibility principle

### User clarification

The user clarified why SkinForge was merged into the launcher workspace: SkinForge should become a tool for users to customize and transform the launcher to their taste, not just a narrow skin-pack editor. The shared workspace is meant to keep SkinForge's creative freedom coordinated with actual PC Cafe Launcher compatibility, schema, and rendering behavior.

### Claude consultation

Codex asked Claude to review the direction and suggest concise principles. Claude agreed with recording SkinForge as a launcher customization tool and recommended compatibility principles around schema contracts, render parity, version gating, forward/backward safety, creative freedom within guardrails, and user data protection.

### Documentation updated

- Root `AGENTS.md`: added a SkinForge product direction and compatibility principles section.
- Root `CLAUDE.md`: added SkinForge's broader customization goal and schema/rendering compatibility note.
- `outputs\SkinForgeEditor\README.md`: changed the opening description from a narrow skin bundle editor to a launcher customization editor and added a product direction section.
- `outputs\SkinForgeEditor\CLAUDE.md`: expanded SkinForge project context and product rules for preview/runtime parity, compatibility ranges, and reversible import/export.

### Working rule going forward

SkinForge can expand creatively, but schema, exported ZIP/patch metadata, SkinForge preview, and launcher runtime rendering must be treated as one coordinated contract. If one side needs new expressiveness, update the launcher and editor together rather than letting behavior drift.

No code changes, package build, launcher packaging, or GitHub release upload was performed for this direction-setting update.

## 2026-07-09 KST - SkinForge launcher-owned customization boundary

### User clarification

The user approved the direction where SkinForge becomes bound to the installed launcher instead of behaving like a completely separate skin installer workflow. The important refinement is that the launcher must enforce the allowed modification range, while SkinForge should maximize creative freedom inside that launcher-enforced range.

The final product goal is arbitrary-image customization: users should be able to bring images that were not prepared for the launcher schema and use SkinForge to crop, transform, recolor, bake, and adapt them into launcher UI backgrounds and accessory images that look natural.

### Documentation updated

- Added `outputs\SkinForgeEditor\docs\CUSTOMIZATION_CONTRACT.md`.
- Root `AGENTS.md` and `CLAUDE.md` now reference the launcher-owned guardrail model.
- `outputs\SkinForgeEditor\README.md` and `outputs\SkinForgeEditor\CLAUDE.md` now point future work to the customization contract.

### Working rule going forward

The launcher owns schema validation, safe bounds, dry-run/apply behavior, backup, rollback, and user data protection. SkinForge owns the creative workflow: arbitrary image import, palette extraction, visual adjustments, canvas editing, and baking unsupported visual freedom into launcher-supported image assets.

If SkinForge can preview a customization that the launcher cannot reproduce, the option must be labeled as requiring launcher extension or the launcher/schema must be expanded before it becomes a normal supported feature.

No code changes, package build, launcher packaging, or GitHub release upload was performed for this direction-setting update.

## 2026-07-09 KST - SkinForge Phase 0 contract model and skin-pack modernization track

### User request

The user approved starting the large SkinForge redesign immediately and later clarified that the previously created skin packs should also be modernized to match the new SkinForge direction.

The working product goal is a launcher-bound customization studio: SkinForge should let users import arbitrary images, adapt them visually, and export/apply only within launcher-enforced compatibility bounds.

### Claude consultation

Codex consulted Claude before implementation. Claude recommended avoiding a large UI rewrite first and starting with a Phase 0 foundation:

- Extract a pure model/adapter and validation layer from the current SkinForge UI.
- Keep the existing UI mostly intact while making export behavior contract-driven.
- Treat legacy skin packs as fixtures and modernization backlog until the contract stabilizes.
- Keep `windows_bloom_blue` as the current canonical bundled template.

Codex consulted Claude again after implementation. Claude recommended tightening the schema import boundary, defining validation severity, documenting baked image adjustment limitations, and adding deterministic model checks.

### Implemented

- Added `outputs\SkinForgeEditor\src\launcherSkinSchemaSnapshot.js` as a local launcher schema snapshot so SkinForge does not import live launcher docs at runtime.
- Added `outputs\SkinForgeEditor\src\skinModel.js` with shared asset keys, slug generation, export model creation, manifest/patch contract metadata, and validation.
- Added `outputs\SkinForgeEditor\scripts\check-skin-model.mjs` and the `pnpm run check:skin-model` script.
- Updated `outputs\SkinForgeEditor\src\App.jsx` so ZIP export is driven by `createSkinExportModel(...)` and blocked only when validation status is `blocked`.
- Added the export panel's launcher contract summary with status, badges, and validation issues.
- Updated `outputs\SkinForgeEditor\src\styles.css` for the launcher contract panel.
- Added `outputs\SkinForgeEditor\docs\REDESIGN_ROADMAP.md`.
- Added `outputs\SkinForgeEditor\docs\SKIN_PACK_MODERNIZATION.md`.
- Updated `outputs\SkinForgeEditor\docs\CUSTOMIZATION_CONTRACT.md` with validation severity and Phase 0 limitations.
- Updated `outputs\SkinForgeEditor\README.md` with the new roadmap and skin-pack modernization references.

### Skin-pack modernization notes

The current modernization track is documented rather than fully re-authoring packs in this step. Existing packs should become compatibility fixtures first, then be rebuilt once the contract/dry-run path is stable.

Current inventory:

- SkinForge bundled template: `outputs\SkinForgeEditor\public\skins\windows_bloom_blue`
- Launcher-side legacy patches:
  - `outputs\PySidePcCafeLauncher\skins\patches\windows_bloom_blue_patch.json`
  - `outputs\PySidePcCafeLauncher\skins\patches\mecha_lobby_blue_patch.json`
  - `outputs\PySidePcCafeLauncher\skins\patches\stellar_command_patch.json`
  - `outputs\PySidePcCafeLauncher\skins\patches\rift_gold_patch.json`

Observed modernization needs:

- Add complete schema/version/compatibility metadata.
- Normalize manifests, previews, patch paths, and asset roles.
- Decide which packs need new background artwork versus token-only treatment.
- Preserve launcher user data and do not mutate `outputs\PySidePcCafeLauncher\skins` personal applied data without explicit instruction.

### Validation

- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Playwright/Chrome basic render smoke passed.
- Playwright/Chrome export panel smoke verified the `런처 계약` section visually.
- Temporary smoke screenshots and temporary scripts were removed after verification.

### Notes

- Running the SkinForge build generated `outputs\SkinForgeEditor\node_modules` and `outputs\SkinForgeEditor\dist`. These are generated artifacts and should remain excluded from packaging/commit scope.
- No launcher packaging, GitHub release upload, or protected user data edit was performed.

## 2026-07-09 KST - SkinForge Phase 1 Import & Adapt background slice

### User request

The user asked to proceed directly into Phase 1 and later clarified that Codex and Claude may continue through the full project without stopping after every small decision. The user only wants brief updates whenever a phase is completed.

### Claude consultation

Before implementation, Codex asked Claude to define a practical Phase 1 scope. Claude recommended a single-background import/adapt slice: PNG/JPG/WebP import, schema-driven target size, declarative transform, launcher-like preview, and existing ZIP export path reuse.

After implementation, Codex sent Claude the summary and validation results. Claude requested additional checks for corrupt/empty images, downscale and non-16:9 imports, and exported ZIP background dimensions. Codex addressed these before marking the phase complete.

### Implemented

- Added `outputs\SkinForgeEditor\src\importAdapt.js`.
- Extended `outputs\SkinForgeEditor\src\launcherSkinSchemaSnapshot.js` with launcher background reference size and window limits.
- Updated `outputs\SkinForgeEditor\src\App.jsx`:
  - Background panel now has a `가져오기 & 맞춤` section.
  - The main import input now accepts `.zip,.png,.jpg,.jpeg,.webp`.
  - Imported background images are validated before acceptance.
  - Empty/corrupt/unsupported/oversized images are blocked.
  - Imported backgrounds apply `background_asset_*` transform fields and bake through the existing export path.
  - The panel shows source size, output size, fit mode, file size, and import warnings.
  - Stage canvas size chip now follows the launcher background target.
- Updated `outputs\SkinForgeEditor\src\styles.css` for the Import & Adapt panel.
- Updated `outputs\SkinForgeEditor\scripts\check-skin-model.mjs` with import/adapt helper assertions.
- Added `outputs\SkinForgeEditor\docs\PHASE1_IMPORT_ADAPT.md`.
- Updated `outputs\SkinForgeEditor\README.md` to link the Phase 1 note.

### Validation

- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Chrome/Playwright smoke imported a generated 160x90 PNG and verified:
  - source dimensions shown as `160 x 90`
  - target/output shown as `1344 x 756`
  - status showed image applied/baked to launcher size
  - launcher preview rendered visibly
  - no console errors
- Additional Chrome/Playwright smoke imported:
  - downscale source `4000 x 3000`
  - non-16:9 source `512 x 512`
  - both showed target/output `1344 x 756`
- Export smoke downloaded the SkinForge ZIP and verified `background.jpg` inside the ZIP is `1344 x 756`.
- Test server, generated images, downloaded ZIP, extracted ZIP folder, screenshots, and logs were removed.

### Known follow-ups

- Direct launcher `--dry-run-skin` / `--apply-skin` round-trip is still a later phase because the launcher-side command path is not wired into SkinForge yet.
- EXIF orientation normalization for imported JPG photos should be revisited when photo-heavy workflows are added.
- Existing legacy skin packs remain modernization backlog and were not re-authored in this phase.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, or protected user data edit was performed.

## 2026-07-09 KST - SkinForge Phase 3 Electron Dry-Run Bridge

### User request

The user asked Codex and Claude to keep moving through the SkinForge launcher-bound redesign and provide only brief reports when each phase is completed.

### Claude consultation

Before implementation, Codex asked Claude to review the proposed Electron bridge. Claude recommended `execFile` with array args, no shell, bounded stdout, temp cleanup in `finally`, narrow preload API, IPC input validation, and a testable bridge helper. After implementation, Claude found no blocker and asked Codex to confirm preload isolation and timeout cleanup. Codex confirmed the BrowserWindow uses `contextIsolation: true`, `nodeIntegration: false`, and `sandbox: true`, then added Windows process-tree cleanup on timeout.

### Implemented

- Added `outputs\SkinForgeEditor\electron\directApplyBridge.cjs`:
  - Exposes a testable `dryRunSkinBridge` helper.
  - Validates IPC ZIP bytes and caps input at 80 MB.
  - Resolves launcher `main.py` from the sibling `PySidePcCafeLauncher` folder, with developer-only `SKINFORGE_LAUNCHER_ROOT` override.
  - Supports developer-only `SKINFORGE_LAUNCHER_PYTHON` override.
  - Runs launcher dry-run with `execFile`, `shell: false`, argument arrays, UTF-8, timeout, `windowsHide`, and bounded output.
  - Writes only to a unique temp directory and removes it in `finally`.
  - Uses `taskkill /T /F` on Windows timeout paths to reduce orphan process risk.
  - Returns structured bridge failures for invalid request, launcher missing, timeout, and unexpected errors.
- Added `outputs\SkinForgeEditor\electron\preload.cjs`:
  - Exposes only `window.skinforgeDirectApply.dryRunSkin({ filename, bytes })`.
- Updated `outputs\SkinForgeEditor\electron\main.cjs`:
  - Registers the dry-run IPC handler.
  - Loads the preload while keeping context isolation, no node integration, and sandbox mode.
- Updated `outputs\SkinForgeEditor\src\App.jsx`:
  - Reuses one `createCurrentSkinBundle()` path for ZIP export and direct-apply review.
  - Electron sessions call the launcher dry-run bridge and display the real launcher JSON.
  - Browser/Vite sessions continue using the stub fallback.
  - Real apply remains disabled.
- Updated `outputs\SkinForgeEditor\src\directApplyAdapter.js`, `outputs\SkinForgeEditor\src\styles.css`, `outputs\SkinForgeEditor\docs\DIRECT_APPLY_CONTRACT.md`, and `outputs\SkinForgeEditor\README.md` for new statuses, bridge documentation, and current product behavior.

### Validation

- `node --check electron\main.cjs`, `electron\preload.cjs`, and `electron\directApplyBridge.cjs` passed.
- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Bridge unit smoke passed:
  - generated a valid SkinForge ZIP in memory
  - called the real launcher `--dry-run-skin`
  - received `mode = real`, `status = ready`
- Bridge timeout smoke passed with a temporary slow `main.py` and a short timeout.
- Browser/Vite stub fallback smoke passed with no console errors.
- Browser/Vite mocked bridge smoke passed, confirming renderer display of `mode = real`, `status = ready`.
- Smoke test ports were confirmed closed.

### Known follow-ups

- Implement the real `--apply-skin` launcher path only after backup, atomic write, and reload/restart behavior are designed.
- Consider a startup sweep for stale `skinforge-dry-run-*` temp directories if Electron is killed mid-run.
- Decide whether older string-based `contract.schemaVersion` bundles should be accepted or intentionally blocked.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected user data edit, or real skin apply was performed.

## 2026-07-09 KST - SkinForge Phase 3 Launcher Dry-Run CLI

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through the remaining phases, with brief reports after each completed phase.

### Claude consultation

Codex asked Claude for a post-implementation advisory review after adding a launcher-side dry-run path. Claude found no blocking issue, but asked Codex to harden ZIP path handling, ZIP-bomb guardrails, JSON parse failure behavior, and to record the new schema-version coupling between SkinForge and the launcher. Codex applied those hardening items before closing this slice.

### Implemented

- Updated `outputs\PySidePcCafeLauncher\main.py`:
  - Added read-only `--dry-run-skin <zip>` handling before `QApplication` startup.
  - Added structured JSON responses using schema `pc-cafe-launcher-direct-apply/v1`.
  - Kept `--apply-skin` intentionally blocked with a distinct unsupported response.
  - Validates ZIP members without extraction:
    - member count limit
    - uncompressed member size limit
    - total uncompressed size limit
    - internal path safety, including `../`, Windows backslashes, absolute paths, drive paths, duplicate normalized paths, excessive depth, and long names
    - symlink entries blocked
    - compression-ratio guardrail
  - Reads `skin_manifest.json` and the declared patch JSON with bounded reads and `utf-8-sig`.
  - Treats malformed JSON, duplicate JSON keys, non-object JSON roots, missing assets, and schema/contract mismatch as blocked dry-run results.
  - Computes a read-only diff against current launcher skin settings; no user-data write is performed.
- Updated `outputs\SkinForgeEditor\src\launcherSkinSchemaSnapshot.js`:
  - `LAUNCHER_SKIN_SCHEMA_VERSION` is now numeric `1` so SkinForge exports match the launcher's `contract.schemaVersion` requirement.
- Updated `outputs\SkinForgeEditor\docs\DIRECT_APPLY_CONTRACT.md`:
  - `--dry-run-skin` is documented as implemented and read-only.
  - `--apply-skin` remains a later step, gated by dry-run and backup.

### Important contract note

`contract.schemaVersion` is now a numeric cross-project contract. Current launcher dry-run expects `1`, not `"1"` and not the earlier `"skin-pack-v1"` string. Older SkinForge exports using the string form will be blocked with a structured contract-version error. Future changes should either keep this centralized or intentionally add compatibility handling on both sides.

### Validation

- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.
- `python -m py_compile outputs\PySidePcCafeLauncher\main.py` passed.
- Synthetic valid skin bundle ZIP passed launcher dry-run with status `ready`.
- Missing ZIP path returned a structured blocked response.
- Malicious ZIP member tests returned structured blocked responses:
  - `..\evil.txt`
  - `C:/temp/evil.txt`
  - overly deep internal path
- Duplicate JSON key test returned a structured `JSON 파싱 실패` blocked response.
- SkinForge-generated ZIP model passed launcher hardened dry-run.
- `launcher_skin.json` mtime stayed unchanged across dry-run.
- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Temporary smoke ZIP files and Python `__pycache__` were removed.

### Known follow-ups

- Wire SkinForge's direct-apply adapter to call the launcher `--dry-run-skin` path from the Electron shell.
- Implement real `--apply-skin` only after dry-run success, backup, atomic write, and reload/restart handling are designed.
- Add compatibility policy if older string-based SkinForge bundles need to remain accepted.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected user data edit, or real skin apply was performed.

## 2026-07-09 KST - SkinForge Phase 3 Direct Apply contract and stub review

### User request

The user asked Codex and Claude to continue the SkinForge redesign toward the final stages without stopping after each small decision, while keeping brief phase-completion reports.

### Claude consultation

Before implementation, Codex asked Claude whether to implement launcher CLI dry-run/apply immediately or start with a safer Phase 3 slice. Claude recommended defining the adapter contract and building SkinForge review UX with a stub first, then adding real `--dry-run-skin`, and leaving `--apply-skin` last after backup/dry-run are in place.

After implementation, Codex sent Claude the summary and validation results. Claude approved closing the first slice with the caveat that the contract must be marked provisional until the launcher CLI exists.

### Implemented

- Added `outputs\SkinForgeEditor\docs\DIRECT_APPLY_CONTRACT.md`.
  - Defines provisional JSON shape for future `PcCafeLauncher.exe --dry-run-skin <bundle-path>`.
  - Defines later `--apply-skin` response expectations.
  - Records safety rules: dry-run read-only, apply gated by dry-run, backup before write, never touch `launcher_apps.json`, ZIP export remains fallback.
  - Explicitly marks the contract as provisional and launcher-authoritative until real CLI exists.
- Added `outputs\SkinForgeEditor\src\directApplyAdapter.js`.
  - Pure in-memory stub only.
  - No filesystem access.
  - No launcher process spawn.
  - Returns `mode = "stub"` and `status = "adapter_stub"` unless export validation is blocked.
  - Keeps `applyAvailable = false`, `exportZipAvailable = true`, and `backupPlan.willWrite = false`.
- Updated `outputs\SkinForgeEditor\src\App.jsx`.
  - Added a `런처 적용 검토` panel in the export/review section.
  - `적용 전 검토` runs the stub adapter and shows schema, mode, asset counts, planned backup, restart guidance, diff summary, and warnings.
  - `런처에 바로 적용` remains disabled.
- Updated `outputs\SkinForgeEditor\src\styles.css` for the direct-apply review panel.
- Updated `outputs\SkinForgeEditor\scripts\check-skin-model.mjs` with direct-apply stub contract assertions.
- Updated `outputs\SkinForgeEditor\docs\CUSTOMIZATION_CONTRACT.md` and `outputs\SkinForgeEditor\README.md` to link/direct the contract.

### Validation

- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Chrome/Playwright smoke passed:
  - opened the export/review section
  - clicked `적용 전 검토`
  - verified direct-apply status `adapter_stub`
  - verified displayed schema `pc-cafe-launcher-direct-apply/v1`
  - verified displayed mode `stub`
  - verified `launcher_skin.json` backup wording is planned, not performed
  - no console errors
- Temporary server logs were removed.

### Known follow-ups

- Implement real launcher `--dry-run-skin` as a read-only CLI path.
- Wire SkinForge real adapter behind the same contract.
- Implement `--apply-skin` last, gated by successful dry-run and mandatory backup.
- Runtime/rendering fidelity remains unvalidated until the launcher CLI exists.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected user data edit, launcher CLI apply, or launcher process call was performed.

## 2026-07-09 KST - SkinForge Phase 2 Compose Canvas

### User request

The user asked Codex and Claude to continue the SkinForge redesign through later phases, with only brief reports after each phase is completed.

### Claude consultation

Before implementation, Codex asked Claude to define the Phase 2 canvas scope. Claude recommended keeping the work narrow: add a layer list, sync list/canvas selection, reuse the existing `*_asset_*` transform state, add keyboard nudging, and defer undo, z-order, grouping, opacity/blend, snapping, arbitrary layer types, and live launcher round-trip validation.

After implementation, Codex sent the summary and validation results to Claude for advisory review. Claude flagged non-blocking caveats around click pass-through, handle reachability, keyboard focus scope, hidden+modified state priority, and preview/launcher drift. Codex addressed the immediate UI/documentation items before closing the phase.

### Implemented

- Updated `outputs\SkinForgeEditor\src\App.jsx`:
  - Added a canvas panel layer list for launcher asset keys.
  - Layer rows now select the same `selectedAssetKey` used by the preview transform box.
  - Clicking editable preview regions while already in the preview section keeps the user in the preview section.
  - Added focused transform-box keyboard nudge:
    - Arrow keys: 1 px
    - Shift+arrow keys: 10 px
    - Escape: return to background target
  - Layer rows show default, modified, clamped, and removed states.
  - Hide/show and per-layer reset use existing `removedAssets` and `*_asset_*` UI keys.
  - Hidden layers keep transform state so showing them again restores placement.
- Updated `outputs\SkinForgeEditor\src\styles.css`:
  - Added layer list styling.
  - Added transform-box clamped/focus styling.
  - Made selected transform-box interiors click-through so large frames do not block direct canvas selection.
  - Kept movement and resize available through the visible label and handles, moved inside the preview to avoid clipping.
- Updated `outputs\SkinForgeEditor\scripts\check-skin-model.mjs` with assertions that composition `*_asset_*` values survive export model creation.
- Added `outputs\SkinForgeEditor\docs\PHASE2_COMPOSE_CANVAS.md`.
- Updated `outputs\SkinForgeEditor\docs\CUSTOMIZATION_CONTRACT.md` with compose canvas ownership, state priority, and interaction guardrails.
- Updated `outputs\SkinForgeEditor\README.md` to link the Phase 2 note.

### Validation

- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Chrome/Playwright smoke passed:
  - canvas layer list rendered
  - `main_frame` layer row selected the transform box
  - focused transform box accepted keyboard nudge
  - direct preview click selected the `button` layer even under the previously selected large frame overlay
  - exported ZIP patch contained `main_frame_asset_offset_x = 1` and `main_frame_asset_offset_y = 10`
  - no console errors
- Temporary server logs and exported smoke ZIP were removed.

### Known follow-ups

- Undo/redo, z-order, grouping, snapping, opacity/blend, arbitrary layers, and live launcher dry-run remain later phases.
- Launcher-side dry-run/apply should eventually become the final authority for preview/runtime drift.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, or protected user data edit was performed.

## 2026-07-09 KST - SkinForge Phase 3 Launcher Apply CLI

### User request

The user asked Codex and Claude to keep progressing SkinForge's launcher-bound workflow through the final stages, while only briefly reporting after each completed phase.

### Claude consultation

Before implementation, Codex asked Claude to review the launcher `--apply-skin` design. Claude approved the overall direction and required three guardrails: revalidate and apply from the same opened ZIP handle, back up overwritten `skins/` files as well as `launcher_skin.json`, and keep any app-dir override gated to CLI subcommands only. Codex implemented those guardrails.

### Implemented

- Updated `outputs\PySidePcCafeLauncher\main.py`:
  - `--apply-skin <zip>` now performs a real launcher-side apply.
  - Apply reuses the same strict bundle validation path as dry-run, then extracts from the same `ZipFile` handle.
  - Only referenced `skins/` files are installed.
  - ZIP paths are still subject to the dry-run path, size, duplicate, symlink, and compression-ratio checks.
  - Existing `launcher_skin.json` is backed up under `skin_backups\<token>`.
  - Existing skin files that would be overwritten are backed up under `skin_backups\<token>\files`.
  - Skin file writes are staged in `.skin_apply_<token>` and moved into place before the final JSON write.
  - `launcher_skin.json` is written through a temp file and `os.replace`.
  - Existing `language`, `detail_panel_visible`, `icon_only`, and `icon_size` are preserved.
  - `launcher_apps.json` is never touched.
  - `PCCAFE_LAUNCHER_APP_DIR` is honored only by direct-apply CLI subcommands and was added for temp-folder tests.
  - Apply returns a superset of the dry-run JSON with `applied`, `install`, `backup`, and `rollback` fields.
- Updated `outputs\SkinForgeEditor\docs\DIRECT_APPLY_CONTRACT.md` and `outputs\SkinForgeEditor\README.md`:
  - Launcher CLI apply is documented as implemented.
  - SkinForge UI apply remains disabled until a confirmation/apply bridge is added.

### Validation

- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.
- `python -m py_compile outputs\PySidePcCafeLauncher\main.py` passed.
- Normal apply smoke passed in a temporary app directory using `PCCAFE_LAUNCHER_APP_DIR`:
  - launcher JSON was updated in the temp app dir
  - referenced skin files were installed
  - overwritten skin asset was backed up
  - previous language/detail/icon-only/icon-size settings were preserved
  - temp extraction directory was removed
- Blocked apply smoke passed:
  - malicious/invalid ZIP was rejected
  - temp app `launcher_skin.json` stayed unchanged
  - no backup directory was created
- Existing real `outputs\PySidePcCafeLauncher\launcher_skin.json` mtime stayed unchanged during tests.
- Python `__pycache__` was removed after validation.

### Known follow-ups

- Wire SkinForge Electron apply bridge and user confirmation UI.
- Add a rollback CLI if rollback tokens should become user-facing.
- Until rollback CLI/UI exists, rollback is manual from `skin_backups\<token>\launcher_skin.json` and `skin_backups\<token>\files`.
- Consider a startup or maintenance sweep for old `skin_backups` beyond the existing retention cap.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or SkinForge UI apply was performed.

## 2026-07-09 KST - SkinForge Phase 3 SkinForge Apply Bridge UI

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign toward the final stages, with brief reports after each completed phase.

### Claude consultation

Codex asked Claude for an advisory review after implementation. Claude agreed the real dry-run gate, confirmation step, backup/rollback token display, protected `launcher_apps.json`, and browser stub separation are the right boundary. Claude recommended the next phase should be rollback and parity hardening before packaging or release.

### Implemented

- Updated `outputs\SkinForgeEditor\electron\directApplyBridge.cjs`:
  - Added `skinforge:apply-skin`.
  - Reused the temp ZIP, strict bytes validation, `execFile` argument array, UTF-8 stdout parsing, timeout handling, and process-tree kill behavior.
  - Exposes both `dryRunSkinBridge` and `applySkinBridge`.
- Updated `outputs\SkinForgeEditor\electron\preload.cjs` and `electron\main.cjs`:
  - Exposes `window.skinforgeDirectApply.dryRunSkin(...)`.
  - Exposes `window.skinforgeDirectApply.applySkin(...)`.
- Updated `outputs\SkinForgeEditor\src\App.jsx`:
  - Reuses the current export ZIP for dry-run, export, and direct apply.
  - Enables direct apply only for a real launcher response with status `ready` or `warning` and `actions.applyAvailable = true`.
  - Requires a user confirmation dialog before applying.
  - Calls the Electron apply bridge and displays launcher backup path and rollback token.
  - Keeps browser/Vite fallback as stub-only with direct apply disabled.
- Updated `outputs\SkinForgeEditor\src\directApplyAdapter.js`, `README.md`, and `docs\DIRECT_APPLY_CONTRACT.md`:
  - Browser fallback wording now states that only Electron calls the real launcher CLI.
  - Direct apply bridge is documented as implemented.
  - Contract remains provisional until rollback UI and hot-reload/parity behavior are finalized.

### Validation

- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.
- `node --check electron\main.cjs`, `electron\preload.cjs`, and `electron\directApplyBridge.cjs` passed.
- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Browser/Vite fallback smoke passed:
  - Export/review section opened.
  - Local stub review produced `adapter_stub`.
  - Direct apply stayed disabled.
  - Updated fallback warning mentioned no `--dry-run-skin` launcher call.
  - No console warnings/errors.
- Electron apply bridge smoke passed against a temporary launcher app directory:
  - Bridge called launcher `--apply-skin`.
  - Temp `launcher_skin.json` updated.
  - Temp skin asset installed.
  - Existing `language` and `icon_size` settings stayed preserved.
  - Backup path was created.
- Failed smoke attempts used malformed test ZIP manifests only; temporary test folders were cleaned up.

### Known follow-ups

- Implement user-facing restore from rollback token, likely launcher `--restore-skin <token>` plus SkinForge "revert last apply".
- Add apply-in-progress guard or lock behavior and verify interrupted/concurrent apply handling.
- Add a launcher/SkinForge render parity smoke for a small fixture set before packaging direct apply as production-ready.
- Keep packaging/release deferred until rollback and parity are proven.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or real installed launcher apply was performed.

## 2026-07-09 KST - SkinForge Phase 6-1 Rollback Restore UX

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through the final stages, while only giving brief phase-completion reports.

### Claude consultation

Claude recommended rollback and parity hardening before packaging. After the first restore implementation, Claude specifically flagged token path traversal, untrusted `metadata.json`, delete-newly-created safety, interrupted restore behavior, and rollback-of-rollback. Codex addressed the immediate restore safety items before closing the phase.

### Implemented

- Updated `outputs\PySidePcCafeLauncher\main.py`:
  - Added `--restore-skin <backup-token>`.
  - Backup tokens must match the generated timestamp/hex format and resolve inside `skin_backups`.
  - Restore reads `metadata.json` but revalidates every referenced path as a managed `skins/` path.
  - Restore backs up current state first, producing a new rollback token for rollback-of-rollback.
  - Restore copies backed-up files back and deletes files that were newly created by the applied skin.
  - Apply and restore metadata now record SHA256 hashes for written files.
  - Restore blocks if a managed skin file has changed after apply, preventing deletion or overwrite of possible user edits.
  - Symlink restore targets and symlink backup files are blocked.
- Updated `outputs\SkinForgeEditor\electron\directApplyBridge.cjs`, `electron\preload.cjs`, and `electron\main.cjs`:
  - Added `skinforge:restore-skin`.
  - Added `window.skinforgeDirectApply.restoreSkin({ token })`.
- Updated `outputs\SkinForgeEditor\src\App.jsx`:
  - Added a rollback-token restore button in the direct-apply panel.
  - Restore is enabled only when a real rollback token and Electron restore bridge exist.
  - Restore asks for confirmation and displays source token plus restored/deleted file counts.
- Updated `outputs\SkinForgeEditor\docs\DIRECT_APPLY_CONTRACT.md` and `README.md`:
  - Documented `--restore-skin`, restore JSON, and restore safety rules.

### Validation

- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.
- `python -m py_compile outputs\PySidePcCafeLauncher\main.py` passed, and `__pycache__` was removed.
- `node --check electron\main.cjs`, `electron\preload.cjs`, and `electron\directApplyBridge.cjs` passed.
- `pnpm run check:skin-model` passed.
- `pnpm run build` passed.
- Launcher CLI smoke passed in temporary app directories:
  - apply -> restore restored previous `launcher_skin.json`.
  - overwritten skin asset was restored.
  - newly created patch file was deleted.
  - restore produced a new rollback token.
  - invalid token was blocked.
  - restore was blocked when a managed skin file was modified after apply; the modified file stayed unchanged.
- Electron bridge smoke passed:
  - apply -> restore worked against a temporary app dir.
- Mock UI smoke passed:
  - real dry-run enabled apply.
  - apply enabled rollback restore.
  - restore displayed the new rollback token.

### Known follow-ups

- Add an explicit apply/restore in-progress guard or lockfile to prevent concurrent command overlap.
- Add a render parity test that compares SkinForge preview against the real launcher for fixture skins.
- Consider staged file restore for stronger crash resilience during multi-file restore. Current restore is idempotent for normal re-run paths and protects user-modified files.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or real installed launcher apply/restore was performed.

## 2026-07-09 KST - SkinForge Phase 7 Preview Render Smoke

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports.

### Claude / agent consultation

Claude MCP name routing was unavailable in this Codex session, so Codex used a read-only subagent review. The subagent agreed that a bounded SkinForge preview render smoke is appropriate before heavier launcher-vs-editor pixel parity, and recommended adding screenshot variance, resolved asset checks, and failed request/page error detection. Codex implemented those hardening items.

### Implemented

- Added `outputs\SkinForgeEditor\scripts\check-preview-render.mjs`:
  - Starts SkinForge with a temporary Vite server.
  - Opens the app in Playwright.
  - Verifies `.launcher-preview` renders at the expected 1344x756 CSS size.
  - Verifies key launcher-like asset anchors exist.
  - Verifies dock buttons, icon grid items, and action buttons render.
  - Verifies wallpaper/frame/button image CSS resolves.
  - Fails on page errors, console errors, and local request failures.
  - Captures a temporary preview screenshot, checks PNG shape, and checks color/contrast variance so a blank or solid render cannot pass.
  - Cleans up temporary screenshots and server/browser state.
- Added `pnpm run check:preview-render`.
- Updated `outputs\SkinForgeEditor\README.md` and `docs\DIRECT_APPLY_CONTRACT.md` with the new preview render smoke.

### Validation

- `node --check outputs\SkinForgeEditor\scripts\check-preview-render.mjs` passed.
- `pnpm run check:preview-render` passed.
- `pnpm run check:skin-model` passed.
- `pnpm run check:launcher-contract` passed.
- `pnpm run build` passed.

### Known follow-ups

- This smoke verifies SkinForge preview health, not Qt launcher pixel parity.
- A future heavier parity test should render the same fixture through the Qt launcher and compare normalized screenshots after controlling DPI, fonts, and timing.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or real installed launcher apply/restore was performed.

## 2026-07-09 KST - SkinForge Phase 6-3 Launcher Contract Parity Smoke

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports.

### Claude / agent consultation

Claude MCP name routing was unavailable in this Codex session, so Codex recorded the failed advisory attempt and used a read-only subagent review instead. The subagent recommended adding a no-write assertion to the launcher dry-run parity smoke. Codex implemented that recommendation.

### Implemented

- Added `outputs\SkinForgeEditor\scripts\check-launcher-contract.mjs`:
  - Builds deterministic SkinForge ZIP fixtures from the same export model used by SkinForge.
  - Runs the real launcher `--dry-run-skin` with a temporary `PCCAFE_LAUNCHER_APP_DIR`.
  - Verifies a schema-matching bundle is accepted.
  - Verifies a schema-mismatched bundle is blocked.
  - Verifies dry-run does not create `launcher_skin.json`, `skin_backups`, `skins`, or `.skin_apply_restore.lock` in the temporary app dir.
- Added `pnpm run check:launcher-contract`.
- Updated `outputs\SkinForgeEditor\README.md` and `docs\DIRECT_APPLY_CONTRACT.md` with the new verification step.

### Validation

- `node --check outputs\SkinForgeEditor\scripts\check-launcher-contract.mjs` passed.
- `pnpm run check:launcher-contract` passed.
- `pnpm run check:skin-model` passed before the final no-write assertion addition.
- `pnpm run build` passed.
- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.

### Known follow-ups

- This is a contract/parsing parity smoke, not a pixel-level visual diff.
- Future render parity should layer screenshot comparison on top of this deterministic bundle path after Qt/Vite timing, DPI, and font variance are controlled.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or real installed launcher apply/restore was performed.

## 2026-07-09 KST - SkinForge Phase 8 Skin Pack Contract Modernization

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports only.

### Claude / agent consultation

Claude MCP name routing was still unavailable from this Codex session, so Codex used a read-only subagent review for source-safety advice. The reviewer confirmed that `work\...` staging folders should be treated as canonical generated sources and that `outputs\PySidePcCafeLauncher\skins` should not be rewritten during modernization.

### Implemented

- Added `work\modernize_skin_pack_contracts.py` to add explicit skin contract metadata to staging JSON and existing ZIP JSON members.
- Modernized:
  - `outputs\Skin_Installer_Pack\Windows Bloom Blue.zip`
  - `outputs\Skin_Installer_Pack\Stellar Command.zip`
  - `outputs\Skin_Installer_Pack\Mecha Lobby Blue.zip`
  - `outputs\Color_Skin_Profile_Pack_v0.1.zip`
- Updated staging sources under:
  - `work\windows_bloom_blue_skin`
  - `work\stellar_command_skin`
  - `work\skin_installer\payload`
  - `work\color_skin_profile_pack`
- Added `outputs\SkinForgeEditor\scripts\check-skin-packs.mjs`.
- Added `pnpm run check:skin-packs`.
- Updated `outputs\PySidePcCafeLauncher\docs\SKIN_PACK_SPEC.md` so manifest and patch examples include the required `contract` block.
- Rewrote `outputs\SkinForgeEditor\docs\SKIN_PACK_MODERNIZATION.md` into a readable English handoff/backlog document because the previous text was mojibake-corrupted.
- Updated `work\create_windows_bloom_blue_skin.py` and `work\create_stellar_command_skin.py` so copying into launcher runtime/dev skins is opt-in via `--copy-to-launcher-dev-skins`.

### Validation

- `python -m py_compile work\modernize_skin_pack_contracts.py work\create_windows_bloom_blue_skin.py work\create_stellar_command_skin.py` passed.
- `python -c "import ast; ast.parse(open('outputs\\PySidePcCafeLauncher\\main.py', encoding='utf-8').read())"` passed.
- `node --check outputs\SkinForgeEditor\scripts\check-skin-packs.mjs` passed.
- `pnpm run check:skin-packs` passed; all 4 skin ZIPs passed metadata checks and launcher `--dry-run-skin`.
- `pnpm run check:launcher-contract` passed.
- `pnpm run check:preview-render` passed.
- `pnpm run build` passed.
- One generated `__pycache__` directory was removed.

### Packaging / release

No launcher packaging, GitHub release upload, protected real user data edit, or real installed launcher apply/restore was performed. The only ZIP writes were modernization updates to existing generated skin-pack distribution artifacts.

## 2026-07-09 KST - SkinForge Phase 9-1 Import Asset Guardrails

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports only.

### Claude / agent consultation

Claude MCP name routing was unavailable (`Claude` and `claude` were not reachable), so Codex spawned two read-only explorer agents for Phase 9 advice and continued with a bounded local implementation while waiting. Agent results were not required for this first non-conflicting guardrail slice.

### Implemented

- Updated `outputs\SkinForgeEditor\src\importAdapt.js`:
  - Made the unsupported-image message generic rather than background-only.
  - Allows Windows/browser generic `application/octet-stream` images when the filename has a supported `.png`, `.jpg`, `.jpeg`, or `.webp` extension.
- Updated `outputs\SkinForgeEditor\src\App.jsx`:
  - Accessory image replacement now uses the same file and dimension guardrails as background import.
  - Unsupported, empty, oversized, corrupt, or too-large accessory images are rejected before entering preview/export state.
  - Rejected object URLs are revoked.
- Updated `outputs\SkinForgeEditor\scripts\check-skin-model.mjs`:
  - Added coverage for generic Windows-style image MIME handling.
- Updated `outputs\SkinForgeEditor\docs\PHASE1_IMPORT_ADAPT.md`:
  - Documented that accessory assets use the same image import guardrails.

### Validation

- `node --check scripts/check-skin-model.mjs` passed.
- `pnpm run check:skin-model` passed.
- `pnpm run check:preview-render` passed.
- `pnpm run build` passed.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or real installed launcher apply/restore was performed.

## 2026-07-09 KST - SkinForge Phase 9-2 Export Format and ZIP Limit Guardrails

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports only.

### Claude / agent consultation

Read-only explorer agents reviewed Phase 9 risk areas. One pointed out that SkinForge always declares `background.jpg`, but a PNG/WebP imported background could be re-exported as raw PNG/WebP bytes when no adjustment was present. Another pointed out that the launcher dry-run enforces ZIP member/path/size limits that SkinForge should mirror before export/direct-apply.

### Implemented

- Updated `outputs\SkinForgeEditor\src\launcherSkinSchemaSnapshot.js` with launcher ZIP safety limits:
  - max members 128
  - max member bytes 16 MiB
  - max total uncompressed bytes 80 MiB
  - max JSON bytes 1 MiB
  - max member name length 180
  - max member depth 6
  - max compression ratio 200 snapshot value for parity documentation
- Updated `outputs\SkinForgeEditor\src\App.jsx`:
  - `createAdjustedAssetUrl` can now force canvas encoding and throw on bake failure.
  - Background export always re-encodes to JPEG before writing the declared `background.jpg` member.
  - Accessory assets keep their original/PNG-preserving path unless they need adjustment baking.
  - `createCurrentSkinBundle` now stages final entries first, validates launcher ZIP limits, then creates the ZIP only if safe.
  - Export/direct-apply are blocked with user-visible validation issues when final entries exceed launcher limits or image baking/fetching fails.
- Updated `outputs\SkinForgeEditor\scripts\check-preview-render.mjs`:
  - Imports a generated PNG through the real file input.
  - Exports a ZIP through the UI.
  - Verifies the declared `background.jpg` member starts with JPEG magic bytes.
  - Renames the skin to an overlong name and verifies ZIP export is blocked instead of downloaded when generated member paths exceed launcher limits.
- Updated `outputs\SkinForgeEditor\README.md`, `docs\PHASE1_IMPORT_ADAPT.md`, and `docs\CUSTOMIZATION_CONTRACT.md`.

### Validation

- `node --check scripts\check-preview-render.mjs` passed.
- `pnpm run check:preview-render` passed, including PNG import to JPEG export parity and overlong ZIP path export blocking.
- `pnpm run check:skin-model` passed.
- `pnpm run check:launcher-contract` passed.
- `pnpm run check:skin-packs` passed.
- `pnpm run build` passed.
- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.
- Note: `node --check src\App.jsx` is not applicable because Node's syntax checker does not handle the `.jsx` extension directly; Vite build passed instead.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or real installed launcher apply/restore was performed.

## 2026-07-09 KST - SkinForge Phase 10 Direct Apply Bridge Smoke

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports only.

### Implemented

- Added `outputs\SkinForgeEditor\scripts\check-direct-apply-bridge.mjs`.
- Added `pnpm run check:direct-apply-bridge`.
- The smoke imports `electron\directApplyBridge.cjs` directly without launching Electron.
- It verifies:
  - launcher JSON parsing can handle wrapped stdout.
  - launcher `main.py` resolution points to the sibling launcher source.
  - empty ZIP bytes are rejected before launch.
  - oversized IPC ZIP bytes are rejected before launch.
  - invalid restore tokens are rejected before launch.
  - a valid temporary skin bundle reaches launcher `--dry-run-skin`.
  - dry-run with temporary `PCCAFE_LAUNCHER_APP_DIR` does not write `launcher_skin.json`, `skin_backups`, `skins`, or `.skin_apply_restore.lock`.
- Updated `outputs\SkinForgeEditor\README.md` and `docs\DIRECT_APPLY_CONTRACT.md`.

### Validation

- `node --check scripts\check-direct-apply-bridge.mjs` passed.
- `pnpm run check:direct-apply-bridge` passed.
- `pnpm run check:launcher-contract` passed.
- `pnpm run check:preview-render` passed.
- `pnpm run build` passed.
- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, real installed launcher apply/restore, or protected user data edit was performed.

## 2026-07-09 KST - SkinForge Phase 11 Portable Package Smoke

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports only.

### Implemented

- Ran `pnpm run package:portable` for SkinForge.
- Generated `outputs\SkinForgeEditor\release\SkinForge-win32-x64`.
- Added `outputs\SkinForgeEditor\scripts\check-portable-package.mjs`.
- Added `pnpm run check:portable-package`.
- Updated `outputs\SkinForgeEditor\README.md`.

### Validation

- `pnpm run package:portable` passed.
- Portable package structure check confirmed:
  - `SkinForge.exe`
  - `resources\app.asar`
  - `docs\DIRECT_APPLY_CONTRACT.md`
  - `docs\CUSTOMIZATION_CONTRACT.md`
  - `docs\SKIN_PACK_MODERNIZATION.md`
- `node --check scripts\check-portable-package.mjs` passed.
- `pnpm run check:portable-package` passed.
- Generated release folder size was approximately 284 MB.

### Packaging / release

SkinForge portable packaging was performed locally only. No launcher packaging, GitHub release upload, protected real user data edit, real installed launcher apply/restore, or protected user data edit was performed.

## 2026-07-09 KST - SkinForge Phase 12 Final Readiness Sweep

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports only.

### Scope

This phase performed a final local readiness sweep after the SkinForge import/export, launcher contract, direct-apply bridge, skin-pack modernization, and portable package work.

### Validation

- `pnpm run check:skin-model` passed.
- `pnpm run check:launcher-contract` passed.
- `pnpm run check:skin-packs` passed.
- `pnpm run check:direct-apply-bridge` passed.
- `pnpm run check:portable-package` passed.
- `pnpm run build` passed.
- `pnpm run check:preview-render` passed.
- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.
- No `__pycache__` directories remained under `work`, `outputs\PySidePcCafeLauncher`, or `outputs\SkinForgeEditor`.

### Protected data check

- `outputs\PySidePcCafeLauncher\launcher_apps.json` remained at `2026-07-07 02:43:57`.
- `outputs\PySidePcCafeLauncher\launcher_skin.json` remained at `2026-07-07 02:43:37`.
- Latest files under `outputs\PySidePcCafeLauncher\skins` remained from `2026-07-05`, so the launcher runtime skin folder was not rewritten by this final sweep.

### Packaging / release

SkinForge portable package output exists under `outputs\SkinForgeEditor\release\SkinForge-win32-x64`. No launcher packaging, GitHub release upload, real installed launcher apply/restore, or protected user data edit was performed.

## 2026-07-09 KST - SkinForge Phase 6-2 Apply/Restore Lock Guard

### User request

The user asked Codex and Claude to continue the launcher-bound SkinForge redesign through final stages, with concise phase-completion reports.

### Claude consultation

Claude previously recommended closing concurrent/interrupted apply risks before packaging. After implementation, Claude said no blocker remained for moving to render parity tests, but noted fast-follow hardening around stale locks and release ownership. Codex added release ownership verification immediately.

### Implemented

- Updated `outputs\PySidePcCafeLauncher\main.py`:
  - Added launcher-local `.skin_apply_restore.lock`.
  - `--apply-skin` and `--restore-skin` acquire the lock with `os.O_CREAT | os.O_EXCL`.
  - Lock metadata records operation, pid, and timestamp.
  - Lock is released in `finally`.
  - Release checks that the current process owns the lock before deleting it.
  - Stale locks older than 30 minutes can be removed before retrying acquisition.
  - `--dry-run-skin` remains read-only and does not lock.
- Updated `outputs\SkinForgeEditor\docs\DIRECT_APPLY_CONTRACT.md` with the concurrent-write rule.

### Validation

- `ast.parse` for `outputs\PySidePcCafeLauncher\main.py` passed.
- `python -m py_compile outputs\PySidePcCafeLauncher\main.py` passed, and `__pycache__` was removed.
- `pnpm run build` for SkinForge passed.
- Temporary app-dir smoke passed:
  - existing lock blocks `--apply-skin`.
  - normal apply works after lock removal.
  - existing lock blocks `--restore-skin`.
  - a foreign lock owned by another pid is not removed by this process.

### Known follow-ups

- A killed apply/restore may leave a fresh lock until it becomes stale. A future `--force-unlock` or PID liveness check can improve operator recovery.
- Render parity testing is the next high-value phase.

### Packaging / release

No launcher packaging, SkinForge packaging, GitHub release upload, protected real user data edit, or real installed launcher apply/restore was performed.

## 2026-07-09 - SkinForge 이미지 기능 전면 개편 (Claude 주도)

### 경위

- 사용자 요구가 Claude에 직접 접수됨: "이미지를 규격에 구애 받지 않고 불러와서 사용자 입맛대로 편집, 보정 후 스킨으로 적용"하는 에디터 전면 개편.
- CLAUDE.md 대칭 절차에 따라 Codex MCP 사전 협의를 시도했으나 `codex` 호출이 타임아웃(-32001)으로 2회 실패(사전 1회, 사후 1회). 규칙에 따라 원인을 기록하고 Claude가 직접 진행함.
- 작업 범위는 `outputs\SkinForgeEditor`로 한정. 런처 코드는 미변경.

### 구현 내용 (5단계, 각 단계 독립 검증)

1. **순수 모듈 추출**: App.jsx의 조정 어휘/헬퍼/이미지 유틸/`createAdjustedAssetUrl`(굽기 엔진)을 `src/assetAdjustments.js`로 무변경 이동.
2. **범용 가져오기 + 자동 축소**: `src/imageSource.js` 신설. 형식 allowlist 제거(브라우저가 디코드하는 모든 형식 허용: GIF/BMP/AVIF/SVG/ICO 등), EXIF 보정, SVG 결정적 래스터화, 애니메이션 첫 프레임 사용 알림. 최장변 8192px/48MP 초과 시 거부 대신 자동 축소. 하드 거부는 빈 파일/256MB 초과/디코드 실패뿐. `importAdapt.js`의 치수 초과는 error→info로 완화.
3. **크롭 + 편집 워크스페이스**: `*_asset_crop_x/y/w/h`(원본 대비 %) 어휘를 굽기 엔진에 추가(크롭 부재 시 비트 동일 출력=역호환). `skinModel.js`의 `isAssetAdjustmentKey` 정규식에 crop 키와 누락돼 있던 `canvas_width/height` 추가. `src/components/EditWorkspaceModal.jsx` 풀스크린 모달: 8핸들 크롭+비율 프리셋, 회전/기울임/뒤집기, 기존 색 보정 어휘, 세션 스코프 undo/redo(Ctrl+Z/Y), 150ms 디바운스 단일 자산 미리보기(배경=1344×756+오버레이, 부속=9-slice 칩). styles.css는 `.edit-workspace-*` 블록 추가만.
4. **.skinforge 프로젝트**: `src/projectFile.js` (`skinforge.project/1`). project.json + originals/(축소 전 원본 바이트). 재열기 시 원본 재디코드+파라미터 자동 복원=비파괴 재편집. 확장자와 무관하게 내용(project.json)으로 스킨 ZIP과 판별. `scripts/check-project-roundtrip.mjs` 신설(`check:project-roundtrip`).
5. **내보내기 바이트 예산 + 문서**: `encodeCanvasWithinBudget`(배경 JPEG 품질 사다리 0.92→0.6, 부속 PNG 0.85× 반복 축소, 런처 16MB/파일 캡 이하 보장). CUSTOMIZATION_CONTRACT.md(Universal Import Rules, Edit Workspace & Crop, Project File 절 추가), USER_GUIDE.md, userGuide.js, SkinForge CLAUDE.md 체크리스트, README 갱신.

### 검증 결과

- `pnpm run build` + `check:skin-model` + `check:launcher-contract` + `check:preview-render` + `check:skin-packs` + `check:direct-apply-bridge` + `check:project-roundtrip`(신규) 전부 통과.
- Playwright 스모크: BMP/SVG(고유 크기 없음)/10000×6000 PNG 가져오기(자동 축소 안내 확인), 크롭 드래그→미리보기 갱신→undo/redo→적용→내보낸 patch에 `background_asset_crop_*` 반영, 부속 이미지만 토글 정상.
- `package:portable` + `check:portable-package` 통과. 패키지 EXE 스모크: AVIF 디코드 지원 확인, GIF 첫 프레임 알림, 편집 워크스페이스 개폐, direct-apply 브리지 노출 확인.

### Codex 후속 확인 요청

- 진행 중이던 Codex 작업과의 충돌 여부 확인(특히 App.jsx를 건드리는 작업이 있었다면 이번 추출로 라인 위치가 크게 바뀜).
- 스킨 ZIP/patch 스키마는 추가 필드(`*_asset_crop_*`, 기존 tolerant 규칙 내) 외 변경 없음. 런처 dry-run 계약 영향 없음(check:launcher-contract 통과로 확인).
- Codex MCP 타임아웃 원인 점검 권장(codex mcp-server 응답 지연).
