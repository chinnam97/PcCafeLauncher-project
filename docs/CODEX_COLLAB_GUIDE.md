# Claude 주도 + Codex 협업 코딩 가이드

PC Cafe Launcher 저장소에서 **Claude 가 주도(오케스트레이터)** 하고 **Codex 가 구현 협업자**로 참여하는,
**git worktree 병렬 워크플로우** 환경 사용법이다.

---

## 0. 이 환경이 하는 일

- 하나의 작업을 **저장소 바깥의 별도 worktree(= 별도 브랜치)** 에서 격리 진행 → 여러 작업을 병렬로.
- **Claude** 가 작업을 쪼개 배정·리뷰·병합하고, **Codex** 는 배정된 worktree 안에서만 구현.
- 두 에이전트가 **같은 규칙 문서(`AGENTS.md`)** 를 공유해 결과물이 일관됨.

구성 파일:

| 파일 | 역할 |
|---|---|
| `AGENTS.md` | 두 에이전트 공유 규칙(단일 진실 원본). Codex 가 자동 로드 |
| `CLAUDE.md` | Claude 오케스트레이터 전용 지침 (AGENTS.md 참조) |
| `.codex/config.toml` | 프로젝트 전용 Codex 설정(승인/샌드박스) |
| `scripts/bootstrap.ps1` | 1회성 설치·초기화 |
| `scripts/codex-collab.ps1` | worktree 생성/위임/리뷰/병합 헬퍼 |
| `.gitignore`, `.gitattributes` | 사용자 데이터 제외, 줄바꿈 규칙 |

---

## 1. 최초 1회 설치

PowerShell 을 프로젝트 루트에서 열고:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1
```

이 스크립트는 git·npm 확인, Codex CLI 설치 안내, git 저장소 초기화 + 최초 커밋을 처리한다.

### Codex CLI 설치 (수동)

부트스트랩에서 자동 설치하지 않았다면:

```powershell
npm install -g @openai/codex
```

또는 공식 Windows 안내(<https://developers.openai.com/codex/windows>)를 따른다.
Codex CLI 는 오픈소스(Rust)이며 Windows 에서 PowerShell 로 네이티브 실행되거나 WSL2 에서 실행된다.

### 최초 로그인 (1회)

```powershell
codex
```

첫 실행 시 **ChatGPT 계정**(Plus/Pro/Business/Edu/Enterprise 에 포함) 또는 **OpenAI API 키**로 로그인한다.
로그인 후 TUI 를 종료(`Ctrl+C` 또는 `/quit`)하면 이후 비대화형 위임이 가능하다.

---

## 2. 일상 워크플로우

Claude 세션에서 요청을 주면, Claude 는 아래 명령들을 사용해 진행한다. 직접 손으로 돌려도 된다.

### 2-1. 작업 worktree 생성

```powershell
scripts\codex-collab.ps1 new codex/steam-refresh
```

→ `..\PySidePcCafeLauncher-worktrees\codex-steam-refresh` 에 `main` 기준 새 브랜치 worktree 가 생긴다.

### 2-2. Codex 에 위임

```powershell
scripts\codex-collab.ps1 exec codex/steam-refresh "[목표] Steam 게임 새로고침 버튼 추가. [범위] main.py 의 SteamImportWorker, 좌측 도구 바만. [제약] 사용자 데이터 파일 금지, 새 의존성 금지. [검증] python -c ast.parse. [산출] 변경 요약 보고."
```

→ 해당 worktree 안에서 `codex exec` 가 비대화형으로 구현하고 커밋 후보를 만든다.
지시서는 `AGENTS.md` 의 "작업 지시서 형식" 을 따른다.

### 2-3. 리뷰

```powershell
scripts\codex-collab.ps1 diff codex/steam-refresh
```

→ `main...브랜치` diff 와 커밋 로그를 출력. Claude 가 규칙 위반·범위 이탈·회귀를 점검한다.

### 2-4. 병합 + 정리

```powershell
scripts\codex-collab.ps1 merge codex/steam-refresh
```

→ `main` 에 `--no-ff` 병합하고 worktree/브랜치를 정리한다. (`-KeepTree` 로 worktree 유지 가능)

### 기타

```powershell
scripts\codex-collab.ps1 list                 # 현황
scripts\codex-collab.ps1 path  <branch>       # worktree 경로 출력
scripts\codex-collab.ps1 clean <branch>       # 강제 정리
```

---

## 3. 병렬 협업 패턴

서로 **다른 파일/영역** 을 만지는 작업을 동시에 돌릴 때 진가가 나온다.

```powershell
# Claude 가 A 작업을 직접, Codex 에 B·C 를 위임 → 세 갈래 병렬
scripts\codex-collab.ps1 new  claude/skin-preview
scripts\codex-collab.ps1 new  codex/steam-refresh
scripts\codex-collab.ps1 new  codex/i18n-cleanup
scripts\codex-collab.ps1 exec codex/steam-refresh "..."
scripts\codex-collab.ps1 exec codex/i18n-cleanup  "..."
# ... 각자 완료 후 순서대로 리뷰·병합 ...
```

**충돌 예방 규칙**: 한 worktree = 한 브랜치 = 한 작업. 같은 함수를 두 작업이 동시에 고치지 않도록 Claude 가 미리 분할한다. `main.py` 가 단일 대형 파일이라 병합 충돌 가능성이 있으니, 작업을 **서로 다른 심볼/영역** 으로 나누는 것이 핵심이다.

---

## 4. 검증 (모든 병합 전)

```powershell
python -c "import ast; ast.parse(open('main.py', encoding='utf-8').read())"
python main.py    # PySide6 설치된 Windows 에서 스모크 테스트
```

UI 변경은 쉬움/고급 모드 · 한국어/영어 · 최소 1개 스킨에서 눈으로 확인한다. (테스트 스위트는 아직 없음)

---

## 5. 문제 해결

- **`... 스크립트를 실행할 수 없습니다`**: `powershell -ExecutionPolicy Bypass -File scripts\codex-collab.ps1 ...` 로 실행.
- **`codex 를 찾을 수 없음`**: 새 터미널을 열거나 `npm install -g @openai/codex` 재설치. `codex --version` 확인.
- **`dubious ownership` (git)**: `git config --global --add safe.directory <저장소 절대경로>`.
- **worktree 잔재**: `git worktree prune` 후 `scripts\codex-collab.ps1 clean <branch>`.
- **Codex 승인/샌드박스 조정**: `.codex/config.toml` 의 `approval_policy`, `sandbox_mode` 수정. 일시 변경은 CLI 에서 `-c key=value`.

---

## 참고 링크

- Codex CLI 개요: <https://developers.openai.com/codex/cli>
- 비대화형 모드(`codex exec`): <https://developers.openai.com/codex/noninteractive>
- AGENTS.md 가이드: <https://developers.openai.com/codex/guides/agents-md>
- 설정 레퍼런스: <https://developers.openai.com/codex/config-reference>
- Windows 설치: <https://developers.openai.com/codex/windows>
