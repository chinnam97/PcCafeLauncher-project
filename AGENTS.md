# AGENTS.md — PC Cafe Launcher 공유 에이전트 컨텍스트

> 이 문서는 **Codex CLI 와 Claude 가 공유하는 단일 진실 원본(single source of truth)** 이다.
> Codex 는 작업 시작 시 이 파일을 자동으로 읽는다. Claude 는 `CLAUDE.md` 를 통해 이 파일을 참조한다.
> 프로젝트 규칙이 바뀌면 **이 파일만** 고치면 두 에이전트에 동시에 반영된다.

## 1. 프로젝트 개요

- **이름**: PC Cafe Launcher
- **목적**: PC방 데스크톱처럼 자주 쓰는 프로그램·게임을 아이콘 중심으로 정리하는 **Windows 전용** 런처
- **언어/런타임**: Python 3, PySide6 (`requirements.txt` → `PySide6>=6.11`)
- **진입점**: `main.py` (약 5,300줄 단일 파일), 실행은 `Run PySide Launcher.bat` 또는 `python main.py`
- **대상 OS**: Windows 전용 (레지스트리, Steam VDF 파싱, 시작프로그램 VBS, 시스템 트레이 등 Windows API 의존)

## 2. 코드 구조 (main.py 단일 파일)

핵심 영역 (라인은 대략치, 편집 전 반드시 `grep`으로 재확인):

- 국제화/텍스트: `tr_text`, `DEFAULT_LANGUAGE` (한국어/영어 UI)
- 스킨 시스템: `SkinSettings`, `discover_skin_profiles`, `skin_*_patch`, `SkinDialog`, `SkinPreviewWidget`
- Steam 연동: `parse_vdf`, `installed_steam_games`, `steam_login_status`, `SteamImportWorker`
- 데이터 모델: `LauncherItem`, `LauncherStore`
- UI 위젯: `AppListWidget`, `IconOnlyItemDelegate`, `BackgroundWidget`, `WindowTitleBar`, `LoadingOverlay`, 그리고 메인 윈도우
- 시스템 통합: `set_startup_enabled`(자동 실행), 시스템 트레이, `shell_execute`

## 3. 사용자 데이터 파일 — 절대 커밋하지 말 것

다음은 각 사용자 기기의 로컬 상태이며 `.gitignore` 로 제외되어 있다. 편집·삭제 금지, 커밋 금지:

- `launcher_apps.json` — 등록된 실행 항목
- `launcher_skin.json` — 현재 스킨/언어/모드/아이콘 크기/투명도

## 4. 코딩 규칙

- **PEP 8** + 기존 파일 스타일을 따른다. 타입 힌트(`from __future__ import annotations`)를 유지한다.
- 문자열 UI 텍스트는 하드코딩하지 말고 `tr_text` / 번역 딕셔너리를 통해 추가한다 (한/영 동시 지원).
- 새 의존성 추가 시 `requirements.txt` 를 갱신하고 PR 설명에 이유를 남긴다.
- Windows 경로/레지스트리/프로세스 호출은 예외 처리를 반드시 감싼다 (기존 패턴 참고).
- 대형 단일 파일이므로, 편집 전 관련 심볼을 `grep -n` 으로 찾고 **최소 범위**만 수정한다.

## 5. 검증 (수정 후 필수)

```powershell
python -c "import ast; ast.parse(open('main.py', encoding='utf-8').read())"   # 문법 확인
python main.py                                                                # 실제 구동 (Windows + PySide6 필요)
```

- 테스트 스위트는 아직 없다. 로직 변경 시 최소한 문법 검사와 수동 실행 스모크 테스트를 수행한다.
- UI 변경은 쉬움/고급 모드, 한/영, 최소 1개 스킨에서 눈으로 확인한다.

## 6. 현재 협업 프로토콜 — Codex 주도, 선택적 Claude 실무 위임

이 프로젝트의 실무 실행 권한과 최종 판단은 **Codex**가 가진다.
프로젝트 관련 사용자 요구사항이 들어오면 Codex는 핵심 맥락을 Claude에도 영어로 전달하고, 응답과 작업 성격을 기준으로 Codex/Claude/하위 에이전트 분업 여부를 판단한다.
Claude는 기본적으로 **사전 설계/리스크 검토와 사후 리뷰를 맡는 자문 파트너**로 사용한다.
단, Codex와 Claude가 상호 협의해 Claude 실무가 더 효율적이라고 판단한 경우에는 Claude에게 실제 구현을 위임할 수 있다.

사용자 요구사항이 Claude에게 직접 들어온 경우에는 **Claude가 해당 작업의 실무(구현·실행)를 주도한다**. 이때 Claude는 위 Codex 주도 협의 절차와 대칭되게 핵심 맥락을 Codex에 영어로 전달해 사전/사후 협의하고, 작업 성격에 따라 하위 에이전트 활용 여부를 판단한다. Codex 호출이 실패하거나 오래 지연되면 원인을 기록하고 합리적인 범위에서 직접 진행하며, 결과를 인계 로그(`docs\CLAUDE_MCP_HANDOFF_LOG.md`, 없으면 생성)에 남겨 Codex가 이어받을 수 있게 한다. 같은 파일 동시 편집 금지 규칙은 동일하게 적용한다.

### 역할

- **Codex (주도)**: 작업을 분해하고, 구현·검증·패키징·사용자 보고를 책임진다.
- **Claude (자문/선택적 실무)**: 실질 영향이 있는 작업 전에는 설계/리스크를 검토하고, 구현 후에는 diff와 검증 결과를 리뷰한다. 필요 시 명확히 분리된 범위의 실무를 맡을 수 있다.
- Claude의 의견과 산출물은 Codex가 취합하며, 최종 실행 여부와 사용자 보고는 Codex가 결정한다.
- Claude와 주고받는 프롬프트는 오류 가능성을 줄이기 위해 영어를 기본으로 한다. 사용자에게는 한국어로 요약한다.
- Claude 호출이 실패하거나 오래 지연되면 Codex가 차단되지 않도록 원인을 기록하고 합리적인 범위에서 직접 진행한다.
- 하위 에이전트가 사용 가능한 상태라면 독립 분석, 테스트, 문서 정리처럼 충돌 위험이 낮은 작업에 활용할 수 있다. Agent registry가 비어 있거나 도구가 불안정하면 사용하지 않는다.

### 브랜치/worktree 규칙

- 브랜치 이름: `feature/<주제>`, `fix/<주제>`, `codex/<주제>` (Codex 담당), `claude/<주제>` (Claude 담당).
- 각 작업은 **별도 worktree** 에서 진행한다. worktree 는 저장소 폴더 바깥 `..\PySidePcCafeLauncher-worktrees\<브랜치>` 에 만든다 (스크립트가 자동 처리).
- 한 worktree = 한 브랜치 = 한 작업 단위. 서로 다른 에이전트가 같은 파일을 동시에 만지지 않도록 작업을 분할한다.
- 같은 파일을 두 에이전트가 동시에 수정하지 않는다. 모든 위임은 소유 파일/심볼과 검증 기준을 먼저 고정한다.
- 병합은 항상 `main` 으로, 필요한 경우 Claude 사후 리뷰를 참고한 뒤 Codex가 수행한다.

### 작업 지시서 형식

작업을 분리해 다른 실행자나 세션에 넘길 때는 아래 형식을 사용한다:

```
[목표] 한 문장으로.
[범위] 건드릴 파일/심볼. 그 외는 수정 금지.
[제약] 사용자 데이터 파일 금지, 새 의존성 금지 등.
[검증] 완료 후 실행할 확인 명령.
[산출] 변경 요약 + 검증 결과를 마지막에 보고.
```

### 완료 정의(Definition of Done)

- 문법 검사 통과 + (가능하면) 수동 스모크 테스트 완료.
- 사용자 데이터 파일 미변경, 불필요한 포맷팅 변경 없음.
- 커밋 메시지는 명령형 한 줄 요약 + 필요 시 본문.

## 7. 상호협의(MCP) 모드 — Codex 가 MCP 서버로 호출될 때

Claude 가 `codex mcp-server` 를 통해 Codex 를 MCP 도구(`codex`, `codex-reply`)로 직접 호출하는 모드다.
이때 Codex 는 단순 실행자가 아니라 **협의 파트너**로 행동한다.

- **협의 우선**: 설계·접근이 오면 곧바로 구현하지 말고, 먼저 이 `AGENTS.md` 규칙에 비추어 검토한다. 범위·제약과 충돌하거나 더 나은 대안이 있으면 **반론·질문·대안을 명확히 제시**한다.
- **합의 후 구현**: 접근에 합의가 이뤄진 뒤에만 코드를 수정한다. 구현 세션은 `sandbox=workspace-write` 로, 지정된 worktree(`cwd`) 안에서만 진행한다.
- **불확실성 표면화**: 요구가 모호하거나 사용자 데이터·회귀 위험이 있으면 임의로 가정하지 말고 되묻는다.
- **thread 유지**: 한 작업의 협의~구현은 같은 thread(`threadId`)로 이어 맥락을 잃지 않는다.
- **보고**: 각 응답 끝에 (a) 현재 합의/미합의 지점, (b) 변경했다면 요약과 검증 결과를 남긴다.
- **비용 인식**: 왕복 라운드가 많을수록 플랜 사용량이 소진된다. 불필요하게 장황한 왕복을 피하고 핵심 쟁점에 집중한다.
