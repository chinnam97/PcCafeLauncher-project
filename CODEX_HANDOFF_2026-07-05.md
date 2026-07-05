# Codex 작업 인계서 — 코드 리뷰 후속 (2026-07-05)

출처: `CODE_REVIEW_2026-07-05.md`. 형식은 `AGENTS.md` §6 "작업 지시서 형식"을 따른다.

## 실행 원칙 (중요)

- **모든 수정 대상이 `main.py` 단일 파일**이다. `AGENTS.md` §6 "서로 다른 에이전트가 같은 파일을 동시에 만지지 않도록" 규칙에 따라 아래 작업들은 **병렬 금지, 브랜치별 순차 처리**한다.
- 각 브랜치는 리뷰·병합 후 다음 브랜치로 넘어간다. 권장 순서: **T1 → T2 → T3 → T4 → T5 → T6**.
- 편집 전 반드시 `grep -n`으로 심볼 위치 재확인(라인 번호는 2026-07-05 기준 대략치).
- 공통 제약: 사용자 데이터 파일(`launcher_apps.json`, `launcher_skin.json`) 편집·커밋 금지. 새 의존성 금지(표준 라이브러리만). 불필요한 재포맷 금지. 최소 범위 수정.
- 공통 검증: `python -c "import ast; ast.parse(open('main.py', encoding='utf-8').read())"` 통과 필수. 가능하면 `python main.py` 스모크.
- **T5, T6는 리팩터링**이라 회귀 위험이 있으니 T1~T4(버그·안전성) 병합 후 진행 권장.
- P3 MainWindow 전체 분할과 P4 성능 최적화는 아키텍처 판단이 필요해 이 인계서에서 제외(Claude 직접 검토).

---

## T1 — 데이터 저장 내구성 (P0)

브랜치: `fix/store-save-durability`

```powershell
scripts\codex-collab.ps1 new fix/store-save-durability
scripts\codex-collab.ps1 exec fix/store-save-durability "<아래 지시서>"
```

```
[목표] LauncherStore 저장/로드를 데이터 유실에 안전하게 만든다.
[범위] main.py 의 LauncherStore.save (약 1377-1380) 와 load (약 1357-1375) 만.
       - save(): tempfile 로 임시 파일에 쓴 뒤 os.replace() 로 원자적 교체. 전체를 try/except 로 감싸 실패 시 load() 와 동일 패턴으로 QMessageBox 경고 + tr_text 메시지("save_error_title"/"save_error_message" 키를 TRANSLATIONS 한/영에 추가).
       - load(): 파싱 실패(except 분기, 약 1368) 시 items 를 비우기 전에 원본을 launcher_apps.json.bak 로 복사(shutil).
       그 외 심볼·파일 수정 금지.
[제약] launcher_apps.json 은 절대 수정/커밋 금지(로직만 변경). 새 의존성 금지(tempfile/os/shutil 표준). tr_text 로 신규 문자열 한/영 동시 추가.
[검증] python -c "import ast; ast.parse(open('main.py', encoding='utf-8').read())"; 가능하면 python main.py 로 항목 추가→저장 스모크.
[산출] 변경 요약(추가한 tr 키 포함) + 검증 결과를 마지막에 보고.
```

---

## T2 — 경로·프로세스 안전성 (P1)

브랜치: `fix/path-process-safety`

```
[목표] 스킨 에셋 경로 탈출과 open_location 프로세스 호출을 방어한다.
[범위] main.py 의 background_image_path(약 740-747), skin_asset_path(약 870-877), open_location(약 4958-4970) 만.
       - 경로 헬퍼: resolve() 후 APP_DIR.resolve() 하위 경로가 아니면 None 반환(상위 '..' 탈출 차단). 기존 반환 계약(Path|None) 유지.
       - open_location: subprocess.Popen(["explorer.exe", ...]) 호출을 try/except 로 감싸고, 실패 시 조용히 무시 대신 상태바/로그로 흔적을 남긴다. 경로의 큰따옴표 등 특수문자 위생 처리.
       그 외 수정 금지.
[제약] 사용자 데이터 파일 금지. 새 의존성 금지. Windows 프로세스 호출 예외 처리 필수(AGENTS.md §4).
[검증] ast 문법 검사 통과. 정상 로컬 경로 스킨/항목이 여전히 열리는지 스모크.
[산출] 변경 요약 + 검증 결과 보고.
```

---

## T3 — 스킨 로드 복원력 (P1)

브랜치: `fix/skin-load-resilience`

```
[목표] SkinSettings.load 를 필드 단위 방어로 바꿔 한 필드 손상이 전체 설정을 리셋하지 않게 한다.
[범위] main.py 의 SkinSettings.load (약 658-684) 만.
       - 현재 통짜 try/except(약 669-684) 를 필드별 파싱/검증으로 분리. int() 등 변환 실패 시 해당 필드만 기본값으로 대체하고 나머지 사용자 값(accent, background_image, patch_file 등)은 보존.
[제약] launcher_skin.json 수정 금지(로직만). 반환 타입 SkinSettings 유지. 새 의존성 금지.
[검증] ast 문법 검사 통과. 일부러 한 필드를 깨뜨린 임시 스킨으로 나머지 설정 보존되는지 확인(임시 파일은 커밋 금지).
[산출] 변경 요약 + 검증 결과 보고.
```

---

## T4 — 로직 버그 4건 (P2)

브랜치: `fix/logic-bugs`

```
[목표] 리뷰에서 확인된 로직 버그 4건을 수정한다.
[범위] main.py 의 아래 지점만:
       1) status_display_values 의 죽은 if/else(약 3894-3897): 양 분기 코드가 동일. 카테고리 필터가 '전체'가 아닐 때 카테고리명이 표시되도록 의도를 복원하거나, 의도가 없으면 단일 문으로 축약해 죽은 코드 제거.
       2) steam_login_status 최근 사용자 판정(약 1292): mostrecent=="1" 가 없을 때 users[0] 임의 선택 대신, 판정 불가 시 UI 에 '추정'임을 드러내거나 최근 사용자 미표시로 처리.
       3) browse_path 의 .lnk 분기(약 4972-5003): return 으로 빠지며 path_manually_edited=False 를 건너뛰는 불일치 수정(일반 분기와 동일하게 처리하거나, 의도라면 주석 명시).
       4) steam_process_running(약 1237-1252): tasklist 결과 문자열 포함 검사의 위양성 제거. /FO CSV /NH 파싱 또는 'No tasks' 부정 응답 선배제.
       각 항목은 국소 수정, 그 외 심볼 금지.
[제약] 사용자 데이터 파일 금지. UI 문자열 추가 시 tr_text 경유. 새 의존성 금지.
[검증] ast 문법 검사 통과. 가능하면 python main.py 로 카테고리 필터/Steam 상태창 스모크.
[산출] 항목별 변경 요약 + 검증 결과 보고.
```

---

## T5 — 아이콘 팩토리 분리 (P3, 리팩터링)

브랜치: `refactor/icon-factory`

```
[목표] MainWindow 의 순수 아이콘 생성 메서드군을 별도 팩토리로 추출해 God Object 를 줄인다.
[범위] main.py 의 _palette_icon_colors ~ _generated_button_icon (약 3236-3697, self 의존은 self.skin.palette() 뿐).
       - 이들을 ButtonIconFactory(skin: SkinSettings) 클래스(또는 모듈 내 함수군)로 추출하고, MainWindow 는 인스턴스를 보유해 위임만 하도록 변경. 외부 동작(생성되는 아이콘 결과)은 완전히 동일해야 한다.
       호출부 시그니처/결과 불변 유지. 그 외 심볼 금지.
[제약] 동작 회귀 금지(픽셀 동일). 사용자 데이터 파일 금지. 새 파일 분리 여부는 단일 파일 유지 원칙상 main.py 내 클래스로 두는 것을 기본으로 하되, 별도 모듈이 명백히 낫다면 근거를 산출에 남긴다.
[검증] ast 문법 검사 통과. python main.py 로 모든 버튼 아이콘(저장/실행/제거/위치/스킨/모드 등)이 이전과 동일하게 렌더되는지 쉬움/고급·한/영에서 눈으로 확인.
[산출] 변경 요약 + 스모크 결과(확인한 버튼 목록) 보고.
```

---

## T6 — 버튼 비주얼 적용 로직 통합 (P3, 리팩터링)

브랜치: `refactor/button-visuals`

```
[목표] 중복된 버튼 비주얼 적용 메서드들을 매핑 테이블 + 단일 순회로 통합한다.
[범위] main.py 의 apply_detail_button_visuals / apply_compact_button_visuals / apply_filter_button_visuals / apply_icon_size_button_visuals 및 유사 반복(약 3742-3816).
       - (button, key, standard_icon, label_image, icon_image, max_height, force_icon_only) 형태의 매핑을 두고 제네릭 적용 메서드로 통합. 각 버튼의 최종 시각 결과는 동일해야 한다.
       그 외 심볼 금지.
[제약] 동작 회귀 금지. 사용자 데이터 파일 금지. 새 의존성 금지.
[검증] ast 문법 검사 통과. python main.py 로 각 버튼 비주얼이 이전과 동일한지 쉬움/고급·최소 1개 스킨에서 확인.
[산출] 변경 요약 + 스모크 결과 보고.
```

---

## 리뷰·병합 (각 브랜치 공통)

```powershell
scripts\codex-collab.ps1 diff  <브랜치>   # Claude 리뷰
scripts\codex-collab.ps1 merge <브랜치>   # 통과 시 main 병합 + worktree 정리
```

리뷰 체크리스트(CLAUDE.md): §4 코딩 규칙 준수, 사용자 데이터 파일 미변경, 지시서 [범위] 밖 미수정·불필요한 재포맷 없음, §5 검증 통과.
