# PC Cafe Launcher 코드 리뷰 (통합)

- 일자: 2026-07-05
- 대상: `main.py` (5,570행 단일 파일) 및 `skins/patches/*.json`
- 방식: Opus 메인 리뷰 + Sonnet 5 하위 요원 6명 병렬 분석 (읽기 전용)
- 담당 분할: A) Steam 연동, B) 데이터 모델·코어 유틸, C) 스킨·테마, D) UI 위젯·렌더링, E) MainWindow 전반부, F) MainWindow 후반부

---

## 총평

기능은 폭넓고(등록/실행, Steam 가져오기, 스킨 커스터마이징, 다국어, 트레이) 전반적으로 타입 힌트·`tr_text` 국제화·예외 방어 규칙(AGENTS.md §4)이 성실히 지켜지고 있다. 특히 Steam 워커 스레드 처리(`moveToThread` + `finished`/`failed` → `quit`/`deleteLater`)와 스킨 패치 병합의 clamp 방어는 잘 설계돼 있다.

다만 두 가지 구조적 약점이 뚜렷하다. **(1) 사용자 데이터 저장 경로가 무방비**여서 저장 실패 시 크래시 또는 `launcher_apps.json` 손상·유실 위험이 있고, **(2) `MainWindow`가 약 2,900행 God Object**로 UI 빌드·아이콘 렌더링·이벤트·i18n·필터를 모두 떠안고 있다. 나머지는 대부분 중·저 심각도의 방어 코드 보강과 성능 최적화다.

---

## 우선순위별 조치 항목

### P0 — 데이터 유실 방지 (즉시)

**1. `LauncherStore.save()` 원자적 쓰기 + 예외 처리** — `main.py:1377-1380`
현재 `write_text`를 try/except 없이 직접 호출한다. 디스크 풀·권한·파일 잠금(OneDrive 동기화 락 등) 시 예외가 그대로 전파되어 UI가 처리되지 않은 예외로 죽거나, 쓰기 도중 실패하면 `launcher_apps.json`이 잘린 상태로 손상된다. 호출부(`save_selected` 4901, `add_paths` 4697, `apply_steam_games` 4803, `remove_selected` 4951, `toggle_item_favorite` 4091 등)도 아무도 감싸지 않는다.
→ `tempfile` + `os.replace()`로 원자적 교체, 전체 try/except 후 실패 시 `load()`와 대칭으로 `QMessageBox` 경고. (요원 B·F 공동 지적, Opus 직접 확인)

**2. `load()` 파싱 실패 시 원본 백업** — `main.py:1368-1375`
파싱 실패 시 경고창은 뜨지만 즉시 `self.items = []`로 초기화한다. 이후 사용자가 항목을 추가하고 save가 호출되면 원본이 **영구 소실**된다(백업 없음). 손상 원인이 일시적(락)이어도 복구 불가.
→ 손상 감지 시 `launcher_apps.json.bak`으로 복사 후 초기화. (요원 B)

### P1 — 신뢰 경계·안전성 (단기)

**3. 스킨 에셋 경로 탈출(`..`) 미검증** — `main.py:740-747`, `870-877`
`is_absolute()`만 확인하고 `APP_DIR` 하위인지 확인하지 않는다. 패치 JSON의 `assets`/`background`에 `"../../x.png"`가 들어오면 앱 폴더 밖 파일을 읽는다. 사용자가 스킨 패치를 공유·설치하는 경로가 있다면 임의 파일 노출 위험.
→ `resolve()` 후 `APP_DIR.resolve()` 하위 여부 확인. (요원 C)

**4. `open_location`의 `explorer.exe` 호출 무방비** — `main.py:4958-4970`
`subprocess.Popen(["explorer.exe", f'/select,"{path}"'])`에 try/except 없음(AGENTS.md §4 위반), 따옴표 이스케이프도 없어 특수 경로에서 무음 실패.
→ try/except + 경로 위생 처리. (요원 F)

**5. `SkinSettings.load` 전부-아니면-전무 폴백** — `main.py:669-684`
한 필드의 `int()` 변환 실패가 `except Exception`에 걸려 스킨 설정 **전체**를 기본값으로 리셋한다(사용자가 고른 accent·배경·patch_file 동반 소실).
→ 필드 단위 try/except로 손상 필드만 대체. (요원 C)

### P2 — 정확성 버그 (단기)

**6. `status_display_values` 죽은 if/else** — `main.py:3894-3897`
`if category_data in ("", None, "__all__")`의 양 분기 코드가 완전히 동일. 카테고리별 상태 표시 의도가 리팩터링 중 소실된 흔적. (요원 E)

**7. Steam 최근 사용자 오판** — `main.py:1292`
`mostrecent == "1"`이 없으면 무조건 `users[0]`(파일 등장 순, 로그인 시각 아님)을 최근 사용자로 표시 → 로그인 상태창에 잘못된 계정 노출. (요원 A)

**8. `browse_path`의 `.lnk` 분기 플래그 불일치** — `main.py:4972-5003`
`.lnk` 분기는 `return`으로 빠져 `path_manually_edited = False`를 건너뛴다. 이후 `save_selected`의 사용자-편집 판정이 오작동할 수 있음. 의도면 주석 필요. (요원 F)

**9. Steam 실행 감지 위양성** — `main.py:1237-1252`
`tasklist` 출력에 문자열 `"steam.exe"` 포함 여부만 검사 → 필터 실패 메시지에도 포함되어 항상 True로 오판 가능. `/FO CSV /NH` 파싱 권장. (요원 A)

### P3 — 구조 리팩터링 (중기, 회귀 위험 낮음부터)

**10. 아이콘 팩토리 분리** — `main.py:3236-3697` (약 460행)
`_palette_icon_colors`~`_generated_button_icon`은 `self.skin.palette()`만 참조하는 순수 아이콘 팩토리. `ButtonIconFactory(skin)` 별도 클래스/모듈로 추출 가능. 범위 명확 → **Codex 위임 적합**. (요원 E)

**11. 버튼 비주얼 적용 로직 통합** — `main.py:3742-3816`
`apply_detail_button_visuals`/`apply_compact_button_visuals`/`apply_filter_button_visuals`/`apply_icon_size_button_visuals` 등 5~6개가 동일 패턴 반복. 매핑 테이블 + 단일 순회로 통합. (요원 E)

**12. `MainWindow` 분할 (아키텍처 결정)** — `main.py:2633-5102`
트레이·드래그드롭·UI 빌더·i18n을 mixin/컴포지션(`TrayController`, `WindowChromeMixin`)으로 분리 검토. **Claude 직접 처리 영역**. (요원 E·F)

### P4 — 성능·품질 (저)

- `draw_steam_badge`의 `scaled()`를 매 paint마다 실행 → rect 크기 기준 캐싱. `main.py:1607-1617` (요원 D)
- `load_skin_patch`가 캐싱 없이 `paintEvent`마다 파일 I/O+JSON 파싱 반복 → mtime 캐시. `main.py:1990` (요원 C)
- 넓은 `except Exception: continue`(1099, 1201, 1265 등)에 `logging` 한 줄 → "게임이 안 잡힘" 진단 가능. (요원 A)
- `paintEvent` 중복 조건(`main.py:1785`), `favorite_badge_polygon` 매번 재계산 캐시. (요원 D)
- `closeEvent`에서 Steam 스레드 `wait(1500)` 초과 시 처리 경로 보강. `main.py:2749-2756` (요원 F)
- `icon_cache` 무효화/상한 정책 검토(장기 세션 누적). (요원 F)

---

## 코딩 규칙(AGENTS.md §4) 준수 요약

- **타입 힌트**: 대체로 우수. Qt 오버라이드의 `event`/`option`/`index`만 `# noqa: ANN001`로 일관 예외. 단, `_build_ui`에서 만드는 인스턴스 속성(`self.list_widget` 등)은 `__init__` 사전 선언이 없어 정적 분석 불가 → 클래스 애노테이션 추가 권장. (요원 E)
- **`tr_text` 국제화**: 위반 거의 없음. 예외: `_build_ui` 계열이 위젯 생성 시 영어 리터럴을 넣고 `retranslate_ui`가 덮어쓰는 2단 구조(순간 깜빡임·이중 유지보수), `"General"` 기본 카테고리(`main.py:2103`)·`"URI"` 라벨(`2075`) 하드코딩. (요원 D·E)
- **예외 처리**: 레지스트리·프로세스·아이콘 로드는 잘 감쌈. 위반은 **파일 쓰기 경로**(`save()`)와 `open_location`의 `subprocess`. (요원 B·F)

---

## 부록: 요원별 원본 산출물

6개 영역 상세 보고(강점/약점·버그 목록·근거 행)는 각 Sonnet 5 요원이 개별 작성했으며, 위 통합본은 그 교차 검증 결과다. P0 항목은 Opus가 `main.py:1357-1395`를 직접 재확인했다.
