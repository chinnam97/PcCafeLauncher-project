# Codex 네이티브 Windows 앱(GUI)으로 협업하기

PowerShell 스크립트 없이 **Codex 앱**의 GUI만으로 같은 협업 워크플로우를 돌린다.
worktree · 병렬 에이전트 스레드 · Git 리뷰 패널이 앱에 내장돼 있다.

> 핵심: 이 앱은 CLI 와 **같은 Codex 홈(`%USERPROFILE%\.codex`)** 을 쓰고,
> 프로젝트의 **`AGENTS.md` 와 `.codex/config.toml` 을 그대로 읽는다.**
> 즉 우리가 만든 협업 규칙·설정이 GUI 에서도 자동 적용된다. 래퍼(`codex-collab.ps1`)만 안 쓰면 된다.

---

## 1. 설치

Microsoft Store 에서 "Codex" 설치, 또는 터미널에서:

```bat
winget install Codex -s msstore
```

권장 개발 도구(이미 설치돼 있으면 생략): git, Node.js, Python.

```bat
winget install --id Git.Git
winget install --id OpenJS.NodeJS.LTS
winget install --id Python.Python.3.14
```

앱 실행 후 ChatGPT 계정 또는 API 키로 로그인한다.

---

## 2. 프로젝트 열기

- 앱에서 **Add new project**(`Ctrl+O`) → `PySidePcCafeLauncher` 폴더 선택.
- 이 폴더에는 이미 git 저장소, `AGENTS.md`, `.codex/config.toml` 이 있으므로 앱이 규칙과 리뷰 패널을 바로 인식한다.

---

## 3. 협업 (Claude 주도 → Codex 앱 실행)

### 역할 분담은 그대로

- **Claude(주도)**: 작업 분해, 지시서 작성, 결과 리뷰 판단 (이 대화창에서).
- **Codex 앱**: 각 작업을 스레드로 받아 worktree 안에서 구현.

### 흐름

1. **스레드 생성**: Claude 가 만들어 준 지시서를 Composer 에 붙여넣는다. 지시서 형식은 `AGENTS.md` 의 "작업 지시서 형식" 을 따른다.
2. **worktree 로 격리**: 스레드를 worktree 에서 실행하면 main 을 건드리지 않고 병렬로 여러 작업을 돌릴 수 있다. (앱의 Worktrees 기능 — <https://developers.openai.com/codex/app/worktrees>)
3. **병렬 스레드**: 서로 다른 파일/영역 작업은 스레드를 여러 개 띄워 동시에 진행. `main.py` 가 단일 대형 파일이니 작업을 서로 다른 심볼/영역으로 나눠 충돌을 피한다.
4. **리뷰**: 앱의 Review 패널에서 diff 를 확인한다 (Git 필요). Claude 에게 diff 를 붙여 넣어 규칙 위반·범위 이탈을 교차 점검해도 된다.
5. **병합**: 리뷰 통과 후 앱/Git 에서 브랜치를 main 에 병합.

### 샌드박스 안전장치

Composer 에서 권한을 **Default permissions** 로 두면 프로젝트 폴더 밖 쓰기와 무단 네트워크를 차단한다. Full access 는 데이터 손실 위험이 있으니 피한다.

---

## 4. 설정 선택 (Settings)

- **Open in**: 기본 에디터(VS Code 등) 지정.
- **Integrated terminal**: PowerShell / cmd / Git Bash / WSL 중 선택.
- **Agent**: Windows 네이티브(PowerShell) 기본, 필요 시 WSL2 로 전환 후 앱 재시작.

---

## 5. CLI 와 함께 쓰기

앱과 CLI 는 같은 홈을 공유하므로 섞어 써도 된다. WSL 안 CLI 와 인증/세션을 공유하려면:

```bash
export CODEX_HOME=/mnt/c/Users/<windows-user>/.codex
```

---

## 어떤 방식을 쓸까

| | Codex 앱(GUI) | CLI + 래퍼/직접명령 |
|---|---|---|
| 진입장벽 | 낮음(클릭) | 중간(명령) |
| worktree | 내장 | 수동/스크립트 |
| 병렬 스레드 | 내장 | 여러 worktree 수동 |
| 리뷰 | Review 패널 | `git diff` |
| 자동화/CI | 제한적 | `codex exec` 로 강력 |

가벼운 반복·리뷰 중심이면 앱, 스크립트 자동화가 필요하면 CLI 를 쓰면 된다. 규칙(`AGENTS.md`)은 양쪽 공통이다.

## 참고

- Codex 앱 Windows: <https://developers.openai.com/codex/app/windows>
- Worktrees: <https://developers.openai.com/codex/app/worktrees>
- Quickstart(app): <https://developers.openai.com/codex/quickstart?setup=app>
