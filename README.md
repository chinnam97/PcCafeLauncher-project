# PC Cafe Launcher

PC Cafe Launcher는 PC방 데스크톱처럼 자주 사용하는 프로그램과 게임을 아이콘 중심으로 정리하고, 검색, 카테고리, Steam 게임 가져오기, 스킨 커스터마이징을 지원하는 Windows 전용 런처입니다.

## 주요 기능

- 실행 파일, 바로가기 파일, URL, URI 항목 등록
- 아이콘 목록 첫 번째 `+` 아이콘으로 빠른 항목 추가
- 바탕화면 바로가기를 런처 창이나 아이콘 목록 영역에 드래그 앤 드롭 등록
- 좌측 도구 바의 Steam 버튼으로 설치된 Steam 게임 가져오기
- Steam 게임 및 `steam://` URI 항목에 Steam 배지 표시
- 비즐겨찾기 항목에 마우스를 올리면 별+추가 배지가 표시되고, 해당 영역을 클릭해 즐겨찾기 추가/해제
- 아이콘 더블 클릭 또는 실행 버튼으로 항목 실행
- 아이콘 패널만 표시하고 더블 클릭, Enter, Space, 우클릭 실행만 허용하는 아이콘 전용 모드
- 좌측 도구 바의 검색/카테고리 팝업 필터
- 스킨 색상을 반영한 좌측 도구 바 아이콘과 아이콘 중심 버튼
- 아이콘 크기 단계 조절 및 최대/최소 도달 시 버튼 비활성화
- 쉬움/고급 모드 전환
- 쉬움 모드의 아이콘 중심 빠른 작업 버튼
- 고급 모드의 이름, 실행 경로 또는 링크, 카테고리 편집 패널
- 즐겨찾기 항목 별 배지 표시 및 제거 보호
- Steam/URI 항목처럼 위치를 열 수 없는 항목의 위치 열기 버튼 비활성화
- 스킨 프로필, 강조 색상, 폰트 컬러, 배경 이미지, 패널/테두리 투명도 설정
- 이미지 배경 스킨 적용 시 고정 창 크기와 고급 모드 기준 배경 크롭
- 한국어/영어 UI 전환
- Windows 시작 시 자동 실행
- 닫기 버튼에서 최소화, 종료, 취소 선택
- 최소화 시 시스템 트레이 아이콘에서 창 복원
- 이미 실행 중인 상태에서 런처를 다시 실행하면 기존 창을 앞으로 표시하고 안내 메시지 출력

## 기본 사용법

1. 런처를 실행한 뒤 아이콘 목록 첫 번째 `+` 아이콘을 눌러 프로그램이나 바로가기를 추가합니다.
2. 기존 바탕화면 바로가기는 런처의 아이콘 목록 영역으로 끌어다 놓아 추가할 수 있습니다.
3. Steam 게임은 좌측 도구 바의 Steam 가져오기 버튼을 사용하는 것을 권장합니다.
4. 아이콘을 더블 클릭하거나 실행 버튼을 눌러 선택한 항목을 실행합니다.
5. 편집 메뉴의 아이콘 전용 모드를 켜면 아이콘 패널만 남기고 바로가기 실행에 집중할 수 있습니다.
6. 쉬움 모드는 상세 패널을 숨기고 아이콘과 빠른 작업 버튼 위주로 사용합니다.
7. 즐겨찾기는 아이콘 우측 상단의 별 배지 영역을 클릭해 추가하거나 해제합니다.
8. 고급 모드는 우측 상세 패널에서 이름, 실행 경로 또는 링크, 카테고리를 편집합니다.
9. 스킨 버튼에서 스킨 프로필, 배경 이미지, 글자 색, 패널/테두리 투명도를 조정합니다.
10. 런처가 이미 실행 중일 때 다시 실행하면 새 창 대신 기존 창이 앞으로 표시되고 중복 실행 안내가 나타납니다.

## 설치와 제거

- `PcCafeLauncher_Setup.exe`를 실행해 설치합니다.
- 설치 중 추가 작업 화면에서 시작 메뉴 바로가기와 바탕화면 바로가기 생성 여부를 선택할 수 있습니다.
- 설치 완료 화면에서 설치 후 실행, README 열기, 사용자 가이드 PDF 열기 여부를 선택할 수 있습니다.
- 이미 설치된 상태에서 설치 파일을 다시 실행하면 업데이트, 현상 유지, 제거를 선택할 수 있습니다.
- 제거는 Windows 설정/제어판의 앱 목록 또는 시작 메뉴의 제거 바로가기로 진행합니다.

## 포함 문서

- `PcCafeLauncher_User_Guide_KO.pdf`: 주요 UI와 사용법을 이미지와 함께 정리한 사용자 가이드
- `PcCafeLauncher_Package_Changes.txt`: 패키지 변경 기록

## 사용자 데이터

다음 파일은 사용자의 로컬 설정 파일이며, 업데이트 설치 시 보존됩니다.

- `launcher_apps.json`: 등록된 실행 항목 목록
- `launcher_skin.json`: 현재 스킨, 언어, 쉬움/고급 모드, 아이콘 크기, 투명도 설정

배포 패키지에는 개인 로컬 설정 파일이 포함되지 않습니다.
## English summary

PC Cafe Launcher is a lightweight Windows launcher inspired by PC cafe desktop environments. It organizes frequently used apps, games, shortcuts, URLs, and Steam games into a simple icon-based interface.

### Release package

Download the latest installer ZIP from the GitHub Releases page. The release package includes:

- `PcCafeLauncher_Setup.exe`
- `README.md`
- `PcCafeLauncher_User_Guide_KO.pdf`
- `PcCafeLauncher_Package_Changes.txt`

### Notes

The release package does not include user-local launcher settings or skin packs unless specifically stated in a release.
