# 상호협의 환경 — Codex를 MCP로 연동 (Claude ↔ Codex 양방향)

Claude가 Codex를 **MCP 도구로 직접 호출**해 설계 단계부터 반론·합의를 주고받고,
합의된 뒤 구현·리뷰까지 이어가는 상호협의 환경 구성법이다.

> **인증·비용 요약**: Codex를 ChatGPT 플랜 로그인으로 인증했다면 MCP 서버 모드도 **플랜에 포함된 Codex 사용량**을 쓴다. 별도 API 과금 없음. 다만 왕복 호출이 많을수록 플랜 사용량/레이트 리밋이 빨리 소진되니 협의 라운드 수를 관리한다. (API 키 인증일 때만 토큰당 API 요금 발생)

---

## 1. 구조

```
┌────────────┐   MCP(stdio)    ┌───────────────────┐
│  Claude    │ ───────────────▶│  codex mcp-server │
│ (Cowork,   │   codex /       │  (플랜 인증 공유)  │
│  주도자)   │◀─────────────── │  도구: codex,     │
└────────────┘   codex-reply   │       codex-reply │
                                └───────────────────┘
```

- **`codex`**: 새 Codex 세션 시작. 주요 인자 — `prompt`(필수), `cwd`(작업 폴더), `sandbox`(`read-only`/`workspace-write`/`danger-full-access`), `approval-policy`, `base-instructions`, `model`. 응답의 `structuredContent.threadId` 를 이후 대화에 사용.
- **`codex-reply`**: 기존 세션 이어가기. 인자 — `prompt`(필수), `threadId`(필수).

이 두 도구가 곧 "협의 채널"이다. Claude가 `codex`로 논의를 열고, `codex-reply`로 왕복한다.

---

## 2. 설치·연결

### (1) 사전 조건
- Codex CLI 설치 + 최초 1회 `codex` 실행해 **ChatGPT 플랜으로 로그인** (API 키 아님).
- 서버 실행 확인: 터미널에서 아래 명령이 Codex 버전을 출력하는지 확인한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\codex-launch.ps1 --version
```

### (2) Inspector로 도구 노출 점검(선택)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\codex-mcp-server.ps1 -Inspect
```
브라우저에서 `tools/list` 에 `codex`, `codex-reply` 두 도구가 보이면 정상.

### (3) Claude 데스크톱에 커넥터 등록
`.mcp\claude_desktop_codex.snippet.json` 의 `mcpServers` 항목을 Claude 데스크톱 MCP 설정에 병합한다.

- Windows 설정 파일 경로(일반): `%APPDATA%\Claude\claude_desktop_config.json`
- **WindowsApps 별칭 문제**: 이 PC에서 맨 `codex` 는 스토어 앱 실행 별칭(`%LOCALAPPDATA%\Microsoft\WindowsApps\codex`)으로 잡혀, 셸 없이 실행되면 `Access is denied` 로 실패할 수 있다.
- 가장 안정적인 방식은 실제 Codex 네이티브 실행 파일을 `command`에 직접 넣고 `args`에 `mcp-server`만 남기는 것이다.
- 스니펫은 설명용 `"//"` 키 없이 순수 JSON으로 유지한다. Claude 설정에 통째로 붙여넣는 경우 설명 키가 있으면 앱 버전에 따라 거부될 수 있다.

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

런처 단독 점검(실제 바이너리를 찾는지):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\codex-launch.ps1 --version
```

### 문제 해결 메모

- Claude 로그에 `unexpected argument '-N' found`가 보이면 `command`가 `codex`로 되어 있는 상태에서 `-NoProfile` 같은 PowerShell 옵션이 Codex에 전달된 것이다. `command`는 반드시 `powershell`이어야 한다.
- 더 안전하게는 `command`를 PowerShell이 아니라 실제 `codex.exe` 절대경로로 둔다.
- Claude 로그에 `Server transport closed unexpectedly`가 보이면 stdout에 안내문이 섞였거나 WindowsApps 실행 별칭을 잡았을 가능성이 있다. `.mcp\claude_desktop_codex.snippet.json`처럼 실제 `codex.exe` 절대경로로 실행한다.
- `scripts\codex-mcp-server.ps1`는 Inspector 점검용 래퍼이며, 일반 서버 모드에서는 stdout에 안내문을 출력하지 않도록 유지한다.

> 참고: 로컬 stdio MCP 서버 등록 방식은 Claude 데스크톱/Cowork 버전에 따라 커넥터 설정 UI 로 제공될 수 있다. 설정 반영은 **앱 재시작 후(=새 세션)** 부터 유효하다. 등록 후 새 대화에서 `codex` 도구가 보이면 연결 완료.

---

## 3. 상호협의 워크플로우

역할은 그대로 — **Claude 주도, Codex 협의 파트너**. 규칙은 공통(`AGENTS.md` §7).

1. **worktree 준비**: 작업 격리용 worktree 생성 (`git worktree add ...` 또는 `scripts\codex-collab.ps1 new codex/<작업>`).
2. **협의 시작(read-only)**: Claude가 `codex` 도구를 `prompt`=설계안·쟁점, `cwd`=worktree 경로, `sandbox="read-only"` 로 호출. → `threadId` 확보.
3. **왕복 합의**: Codex의 반론·대안을 검토하고 `codex-reply`(같은 `threadId`)로 이어가며 접근을 확정. 이 단계는 파일을 바꾸지 않는다.
4. **구현(workspace-write)**: 합의되면 `sandbox="workspace-write"` 로 전환해 같은 worktree 에서 구현을 지시.
5. **리뷰·병합**: diff 리뷰 후 `main` 병합 + worktree 정리.

### 협의 단계 프롬프트 예 (Claude가 codex 도구에 넘기는 내용)
```
시작 전 AGENTS.md 를 읽어라. 아직 코드를 바꾸지 말고 설계만 협의하자.
[주제] 좌측 도구 바 아이콘 가시성 개선.
[내 제안] 폴백 아이콘 크기를 키우고, standardIcon 폴백 버튼에 스킨 색 기반 커스텀 아이콘 추가.
[묻고 싶은 것] 이 접근의 리스크, 더 나은 대안, 건드리면 안 되는 부분이 있나?
합의되면 그때 구현 범위를 함께 확정하자.
```

---

## 4. 비용·안전 관리

- **협의는 `read-only`로 시작** → 논의 중 우발적 파일 변경 방지.
- **라운드 수 관리** → 각 `codex`/`codex-reply` 호출이 플랜 Codex 사용량을 소진. 핵심 쟁점에 집중하고 장황한 왕복을 피한다.
- **범위 명확한 국소 작업은 협의 생략** → 기존 위임(`codex exec` / `scripts\codex-collab.ps1 exec`)이 더 저렴하고 빠르다. 협의 모드는 애매하거나 설계 판단이 필요한 작업에 쓴다.
- **승인 정책**: `.codex/config.toml` 의 `approval_policy`, `sandbox_mode` 가 세션 기본값. 도구 호출 시 `approval-policy`/`sandbox` 로 개별 오버라이드 가능.

---

## 5. 언제 어떤 모드?

| 상황 | 권장 |
|---|---|
| 설계 판단·트레이드오프 논의가 필요 | 상호협의(MCP) |
| 범위가 명확한 국소 구현·리팩터링 | 위임(exec) |
| GUI로 클릭 협업 | Codex 앱 (`docs\CODEX_APP_GUIDE.md`) |
| 순수 명령 | 직접 명령 (`docs\DIRECT_COMMANDS.md`) |

## 참고
- Codex를 MCP 서버로: <https://developers.openai.com/codex/guides/agents-sdk>
- MCP 설정 레퍼런스: <https://developers.openai.com/codex/mcp>
- 인증(플랜 vs API 키): <https://developers.openai.com/codex/auth>
- 요금: <https://developers.openai.com/codex/pricing>
- 최근 연결 수정/검증 로그: `docs\CLAUDE_MCP_HANDOFF_LOG.md`
