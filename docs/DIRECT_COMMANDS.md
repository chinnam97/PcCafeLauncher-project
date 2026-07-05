# 직접 명령 협업 치트시트 (PowerShell 래퍼 없이)

`scripts\codex-collab.ps1` 없이 **순수 `git` + `codex` 명령** 만으로 같은
worktree 협업 워크플로우를 돌리는 방법이다. PowerShell·cmd·Git Bash 어디서든 동작한다.

> 경로 표기: 아래는 Windows(cmd/PowerShell) 기준 `\` 를 쓴다.
> Git Bash/WSL 에서는 `/` 로 바꾼다 (`../PySidePcCafeLauncher-worktrees/...`).

---

## 0. 최초 1회 (이미 완료했다면 건너뜀)

```bat
git init
git symbolic-ref HEAD refs/heads/main
git config core.autocrlf false
git config user.email "you@example.com"
git config user.name  "Your Name"
git add -A
git commit -m "chore: 초기 커밋 + Claude/Codex 협업 환경 구성"
```

---

## 1. 작업 worktree + 브랜치 생성

`main` 을 기준으로 별도 폴더에 새 브랜치 worktree 를 만든다:

```bat
git worktree add -b codex/steam-refresh ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh main
```

현황 확인:

```bat
git worktree list
git branch -vv
```

---

## 2. Codex 에 위임

worktree 폴더로 이동해서 비대화형으로 실행한다 (작업 폴더 쓰기 허용):

```bat
cd ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh

codex exec --sandbox workspace-write "시작 전 AGENTS.md 를 읽고 규칙을 따른다. 이 worktree 안에서만 작업한다. [목표] Steam 목록 새로고침 버튼 추가. [범위] main.py 의 SteamImportWorker 와 좌측 도구 바만. [제약] 사용자 데이터 파일·새 의존성 금지, UI 문자열은 tr_text 로 한/영 추가. [검증] python -c \"import ast; ast.parse(open('main.py',encoding='utf-8').read())\". [산출] 변경 요약 보고."

cd ..\..\PySidePcCafeLauncher
```

- 이동 없이 실행하려면 루트 옵션을 쓴다 (버전에 따라 지원): `codex exec --cd ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh "..."`. 지원 여부는 `codex exec --help` 로 확인.
- 대화형으로 붙어서 같이 작업하려면 그 폴더에서 그냥 `codex` 실행.

---

## 3. 리뷰

Codex 가 커밋까지 했는지 먼저 확인한다:

```bat
git -C ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh status
git -C ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh log --oneline
```

- **커밋이 있으면** 브랜치 간 비교로 리뷰:

  ```bat
  git diff main...codex/steam-refresh
  ```

- **변경이 커밋되지 않았으면** worktree 안에서 확인 후 직접 커밋:

  ```bat
  git -C ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh diff
  git -C ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh add -A
  git -C ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh commit -m "feat: Steam 목록 새로고침 버튼 추가"
  ```

리뷰 체크: AGENTS.md 코딩 규칙 준수, 사용자 데이터 파일 미변경, 지시서 범위 밖 파일 미수정.

---

## 4. main 병합 + 정리

```bat
git checkout main
git merge --no-ff codex/steam-refresh
```

병합 후 worktree 와 브랜치 정리:

```bat
git worktree remove ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh
git branch -d codex/steam-refresh
```

---

## 5. 병렬 작업

서로 다른 파일/영역이면 worktree 를 여러 개 만들어 동시에 진행한다:

```bat
git worktree add -b codex/steam-refresh ..\PySidePcCafeLauncher-worktrees\codex-steam-refresh main
git worktree add -b codex/i18n-cleanup  ..\PySidePcCafeLauncher-worktrees\codex-i18n-cleanup  main
```

`main.py` 가 단일 대형 파일이라 병합 충돌을 피하려면 작업을 **서로 다른 심볼/영역** 으로 나눈다.

---

## 6. 자주 쓰는 정리 명령

```bat
git worktree list          # 현황
git worktree prune         # 삭제된 worktree 잔재 정리
git worktree remove --force <경로>   # 강제 제거
```

---

## 검증 (병합 전 항상)

```bat
python -c "import ast; ast.parse(open('main.py', encoding='utf-8').read())"
python main.py
```
