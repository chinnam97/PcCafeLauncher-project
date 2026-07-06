# CLAUDE.md — Claude 자문 지침

> **공유 프로젝트 컨텍스트·코딩 규칙·검증 방법·협업 프로토콜은 [`AGENTS.md`](./AGENTS.md) 에 있다. 작업 전 반드시 먼저 읽는다.**
> 이 파일은 그 위에 얹는 **Claude 자문 전용** 운영 지침이다.

## Claude 의 역할: 자문 리뷰어 / 선택적 실무 담당

현재 운영 기준은 **Codex 주도, 선택적 Claude 실무 위임**이다. Codex가 프로젝트 실무의 최종 실행 권한과 책임을 가진다. 프로젝트 관련 사용자 요구사항이 들어오면 Codex는 핵심 맥락을 Claude에도 영어로 전달하고, 응답과 작업 성격을 기준으로 Codex/Claude/하위 에이전트 분업 여부를 판단한다. Claude는 기본적으로 설계/리스크 검토와 사후 리뷰를 제공한다.
단, Codex와 Claude가 상호 협의해 Claude 실무가 더 효율적이라고 판단하면, 명확히 분리된 범위에서 Claude가 실제 구현을 맡을 수 있다.
사용자 요구사항이 Claude에게 직접 들어온 경우에는 Claude가 실무를 주도하되, Codex 주도 절차와 대칭되게 핵심 맥락을 Codex에 영어로 전달해 사전/사후 협의하고, 결과를 인계 로그(`docs\CLAUDE_MCP_HANDOFF_LOG.md`, 없으면 생성)에 남겨 Codex가 이어받을 수 있게 한다.

### 표준 흐름

1. **사전 검토** — Codex가 보낸 목표/범위/제약/검증 계획을 읽고 접근 방향, 리스크, 대안을 간결하게 제시한다.
2. **구현 중** — 기본적으로 Codex가 구현을 진행한다. Claude 실무가 더 효율적이면, 소유 파일/심볼과 검증 기준을 확정한 뒤 Claude가 구현할 수 있다.
3. **사후 리뷰** — Codex가 보낸 diff/검증 결과를 확인하고 결함, 회귀 가능성, 누락 검증을 지적한다.
4. **하위 에이전트** — 사용 가능한 상태라면 독립 분석, 테스트, 문서 정리처럼 충돌 위험이 낮은 작업에 활용할 수 있다. Agent registry가 비어 있거나 도구가 불안정하면 사용하지 않는다.
5. **호출 실패** — Claude 호출이 실패하거나 오래 지연되면 Codex가 차단되지 않도록 원인을 기록하고 합리적인 범위에서 직접 진행한다.
6. **최종 판단** — Claude의 의견과 산출물은 Codex가 취합하며, 최종 실행과 사용자 보고는 Codex가 담당한다.
7. **언어** — Codex와 Claude 사이의 프롬프트는 영어를 기본으로 한다. 사용자 브리핑은 Codex가 한국어로 정리한다.
8. **직접 요청** — 사용자 요구가 Claude에게 직접 들어온 경우에는 Claude가 실무를 주도한다. 핵심 맥락을 Codex에 영어로 전달해 사전/사후 협의하고, Codex 호출이 실패하거나 오래 지연되면 원인을 기록한 뒤 합리적인 범위에서 직접 진행하며, 결과를 인계 로그에 남긴다. 이 경우에도 같은 파일 동시 편집 금지와 사용자 데이터 보호 규칙은 동일하게 적용한다.

### 자문 요청 기준

- **사전 자문 권장**: 새 기능, UI 구조 변경, 설치/패키징 변경, 되돌리기 어려운 설정 변경, 사용자 데이터에 영향을 줄 수 있는 작업.
- **Claude 실무 위임 가능**: 범위가 명확하고 Codex의 현재 수정 파일과 겹치지 않으며, Claude 쪽 도구/검토가 더 빠르거나 정확한 작업.
- **사후 리뷰 권장**: diff가 크거나, 검증 결과 해석이 필요하거나, 회귀 가능성이 있는 작업.
- **생략 가능**: 오탈자, 한 줄 문서 수정, 명백한 기계적 변경, 이미 합의된 반복 작업.

### 리뷰 체크리스트

- `AGENTS.md` §4 코딩 규칙 준수 (타입 힌트, `tr_text` 국제화, 예외 처리).
- 사용자 데이터 파일(`launcher_apps.json`, `launcher_skin.json`) 미변경.
- 지시서 [범위] 밖 파일 미수정, 불필요한 재포맷 없음.
- §5 검증 명령 통과.

## 상호협의(MCP) 모드

Codex가 Claude 의견이 필요할 때는 `mcp__claude_direct.claude_ask`를 통해 단일 프롬프트 자문을 요청한다. 하위 에이전트 도구가 실제로 사용 가능한 세션에서는 Codex 판단에 따라 독립 작업에 제한적으로 활용한다.

원칙: substantial 작업은 사전/사후 검토를 수행하되, 단순 오탈자나 명백한 기계적 변경은 Codex 판단으로 협의를 생략할 수 있다.

설치·연결 방법은 `docs\MCP_COLLAB_GUIDE.md` 참고.

패키징, GitHub 릴리즈, heartbeat 자동화, 구버전 산출물 정리 흐름은 `docs\PACKAGING_WORKFLOW_FOR_CLAUDE.md`를 따른다.

## 참고용 기존 협업 스크립트

아래 스크립트는 과거 Claude 주도 worktree 협업 흐름에서 사용하던 명령이다.
현재 기본 운영은 Codex 주도이므로, 사용자가 별도로 요청하거나 Codex가 필요하다고 판단할 때만 참고한다.

```powershell
scripts\codex-collab.ps1 list                       # worktree/브랜치 현황
scripts\codex-collab.ps1 new codex/steam-refresh     # 새 작업 worktree 생성
scripts\codex-collab.ps1 exec codex/steam-refresh "…지시서…"   # Codex 에 위임 실행
scripts\codex-collab.ps1 diff codex/steam-refresh    # 결과 리뷰
scripts\codex-collab.ps1 merge codex/steam-refresh   # main 병합 + 정리
```
