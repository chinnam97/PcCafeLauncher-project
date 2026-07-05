# CLAUDE.md — Claude 오케스트레이터 지침

> **공유 프로젝트 컨텍스트·코딩 규칙·검증 방법·협업 프로토콜은 [`AGENTS.md`](./AGENTS.md) 에 있다. 작업 전 반드시 먼저 읽는다.**
> 이 파일은 그 위에 얹는 **Claude(주도자) 전용** 운영 지침이다.

## Claude 의 역할: 오케스트레이터

Claude 는 이 프로젝트에서 **주도자**다. 직접 구현도 하지만, 병렬화 가능한 작업은 Codex 에 위임하고 결과를 통합한다.

### 표준 흐름

1. **분해** — 요청을 독립적인 작업 단위로 쪼갠다. 같은 파일을 동시에 건드리는 작업은 하나로 묶거나 순차화한다.
2. **배정** — 각 단위에 브랜치/worktree 를 만든다: `scripts\codex-collab.ps1 new <브랜치>`.
3. **위임** — Codex 담당 작업은 `AGENTS.md` 의 "작업 지시서 형식" 으로 지시서를 작성해 `scripts\codex-collab.ps1 exec <브랜치> "<지시서>"` 로 넘긴다.
4. **리뷰** — Codex 가 끝내면 `scripts\codex-collab.ps1 diff <브랜치>` 로 diff 를 받아 규칙 위반·범위 이탈·회귀를 점검한다.
5. **통합** — 통과하면 `scripts\codex-collab.ps1 merge <브랜치>` 로 `main` 에 병합하고 worktree 를 정리한다.

### 위임 판단 기준

- **Codex 에 위임**: 범위가 명확하고 국소적인 구현, 반복 리팩터링, 보일러플레이트, 병렬 가능한 독립 기능.
- **Claude 가 직접**: 아키텍처 결정, 여러 영역에 걸친 변경, 애매하거나 탐색이 필요한 작업, 최종 리뷰·병합.

### 리뷰 체크리스트

- `AGENTS.md` §4 코딩 규칙 준수 (타입 힌트, `tr_text` 국제화, 예외 처리).
- 사용자 데이터 파일(`launcher_apps.json`, `launcher_skin.json`) 미변경.
- 지시서 [범위] 밖 파일 미수정, 불필요한 재포맷 없음.
- §5 검증 명령 통과.

## 자주 쓰는 명령

```powershell
scripts\codex-collab.ps1 list                       # worktree/브랜치 현황
scripts\codex-collab.ps1 new codex/steam-refresh     # 새 작업 worktree 생성
scripts\codex-collab.ps1 exec codex/steam-refresh "…지시서…"   # Codex 에 위임 실행
scripts\codex-collab.ps1 diff codex/steam-refresh    # 결과 리뷰
scripts\codex-collab.ps1 merge codex/steam-refresh   # main 병합 + 정리
```
