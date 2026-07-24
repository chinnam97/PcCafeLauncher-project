# PC Cafe Launcher Packaging Workflow for Claude

이 문서는 Claude가 PC Cafe Launcher 프로젝트를 읽고 수정할 때, Codex가 실제로 사용하는 패키징 흐름을 재현하거나 검토하기 위한 운영 지침이다.

## 1. 역할과 원칙

- 패키징 최종 책임은 Codex가 가진다.
- Claude는 패키징 전 설계/리스크 검토, 패키징 후 산출물 검토, 또는 명확히 분리된 문서/스크립트 보강을 맡을 수 있다.
- 패키징은 사용자가 요청했거나 자동화 조건이 명확히 충족될 때만 진행한다.
- 단순 코드 수정 직후 즉시 패키징하지 않는다. 자동화가 활성화되어 있으면 30분 무응답 조건과 중복 패키징 방지 조건을 따른다.

## 2. 자동화 옵션

현재 패키징 자동화는 `idle-packaging-after-30-minutes`라는 heartbeat 자동화가 담당한다. 이 자동화는 실제로 삭제/종료하지 않고 ACTIVE 상태를 유지하되, 패키징이 한 번 완료되면 새 프로젝트 작업 관련 사용자 채팅이 들어오기 전까지 논리적으로 일시정지된 것처럼 동작한다.

### 기본 트리거

다음 조건을 모두 만족할 때 자동 패키징을 진행한다.

1. PC Cafe Launcher 프로젝트 관련 사용자 채팅이 있었다.
2. 그 이후 30분 동안 추가 사용자 채팅이 없었다.
3. 해당 변경 사항이 아직 ZIP 패키지와 GitHub 릴리즈에 반영되지 않았다.
4. 사용자가 해당 변경을 패키징에서 제외하라고 하지 않았다.

프로젝트 관련 채팅 예시:

- 런처 기능 수정
- UI/UX 변경
- 스킨/스킨팩/스킨 설치 파일 변경
- 설치 프로그램 변경
- Steam 가져오기, 즐겨찾기, 아이콘, 트레이, 언어, PDF 문서 변경
- 패키징, GitHub 릴리즈, 자동화 설정 변경

### 스킵 조건

다음 경우에는 자동 패키징을 하지 않는다.

- 이미 같은 변경 기준으로 패키징과 GitHub 릴리즈 업로드가 완료됨
- 단순 감사, 시연 완료 보고, unrelated 잡담
- heartbeat 메시지 자체
- 사용자가 “패키징 생략”, “GitHub 업로드 제외”, “별도 패치 파일로만 배포”를 명시함
- 변경 내용이 문서/패치 산출물로만 남아야 하는 작업임

### 자동 패키징 시 수행 작업

자동화가 패키징을 진행하면 다음 순서를 따른다.

1. 최신 릴리즈 버전 확인
2. 다음 패치 버전 결정
3. 필요한 문서/PDF 최신화 여부 확인
4. 런처 EXE 빌드
5. 표준 설치 EXE 빌드
6. 메인 설치 ZIP 생성
7. release manifest 생성
8. manifest 기본 검증
9. 런처 EXE 스모크 테스트
10. GitHub 릴리즈 생성 또는 안전 갱신
11. 바탕화면에 최신 ZIP/manifest 복사
12. 구버전 산출물 삭제 정리
13. `outputs\PcCafeLauncher_Package_Changes.txt`에 결과 누적 기록

### GitHub 업로드 옵션

기본 자동화는 GitHub 릴리즈 업데이트까지 수행한다. 단, 사용자가 특정 작업에서 “GitHub 업로드 제외”를 명시하면 해당 작업은 로컬 패키징까지만 진행한다.

업로드 대상 기본 자산:

- `PcCafeLauncher_Installer_Package_v<version>.zip`
- `Skin_Installer_Pack_v0.1.8.zip`
- `Color_Skin_Profile_Pack_v0.1.zip`
- `release_manifest_v<version>_stable.json`

스킨 설치팩과 색상팩은 메인 ZIP 내부에 넣지 않고 별도 릴리즈 자산으로 첨부한다.

### 패치 전용 옵션

사용자가 “정식 패키징에 포함하지 말고 별도 패치 파일로 배포”라고 지정하면 자동화는 정식 설치 ZIP과 GitHub 릴리즈를 만들지 않는다. 이 경우 필요한 패치 ZIP이나 관련 문서만 만들고, 자동화 heartbeat에서는 “정식 패키징 대상 아님”으로 스킵한다.

### 완료 후 상태

패키징과 릴리즈가 성공하면 자동화는 다음처럼 동작한다.

- 자동화 자체는 ACTIVE 상태 유지
- 새 프로젝트 작업 관련 사용자 채팅이 들어오기 전까지 중복 패키징하지 않음
- 상태 메시지는 “논리적 일시정지”로 간주
- 다음 프로젝트 관련 채팅이 감지되면 다시 30분 무응답 조건을 감시

### 삭제 정리 옵션

패키징 성공 후에는 PC 용량 확보를 위해 구버전 산출물을 삭제한다. 단, 삭제 범위는 반드시 `outputs`, `work`, 바탕화면의 관련 ZIP/manifest로 제한한다.

삭제 금지:

- 소스 코드
- 사용자 데이터
- 설치 대상 폴더
- `work\installed_update_backups`
- 현재 최신 패키지
- 현재 최신 manifest
- 현재 최신 스킨 설치팩/색상팩

## 3. 절대 포함하거나 수정하지 않을 사용자 데이터

아래 항목은 로컬 사용자 상태다. 패키징에 포함하거나 임의로 수정/삭제하지 않는다.

- `outputs\PySidePcCafeLauncher\launcher_apps.json`
- `outputs\PySidePcCafeLauncher\launcher_skin.json`
- `outputs\PySidePcCafeLauncher\skins`
- `work\installed_update_backups`
- 임시 레지스트리 백업, 개인 테스트 파일

메인 설치 ZIP 안에는 개별 스킨팩도 넣지 않는다. 사용자가 예외적으로 요청했을 때만 스킨팩, 스킨 설치 파일, PDF 등을 함께 묶는다.

## 4. 버전 결정

1. GitHub 최신 릴리즈를 확인한다.

```powershell
gh release list --repo chinnam97/PcCafeLauncher-project --limit 5
```

2. 일반 패키징은 최신 stable의 다음 패치 버전을 사용한다.
   예: 최신이 `v0.1.12`이면 다음은 `v0.1.13`.

3. beta 패키징은 `v<version>-beta` 또는 `v<version>-beta.1` 형식을 사용한다.

4. 현재 기본 채널은 `stable`이다.

## 5. 사전 검증

패키징 전 최소 검증:

```powershell
python -c "import ast, pathlib; ast.parse(pathlib.Path('outputs/PySidePcCafeLauncher/main.py').read_text(encoding='utf-8'))"
python -m py_compile outputs\PySidePcCafeLauncher\main.py
```

설치/서명/릴리즈 스크립트를 수정했다면 PowerShell 파서 검사도 수행한다.

```powershell
$files = @(
  '.\work\build_standard_installer.ps1',
  '.\work\create_release_manifest.ps1',
  '.\work\verify_release_manifest.ps1',
  '.\work\sign_release_artifacts.ps1'
)
foreach ($file in $files) {
  $tokens = $null
  $errors = $null
  [System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path $file), [ref]$tokens, [ref]$errors) > $null
  if ($errors.Count) { $errors | ForEach-Object { Write-Error $_ }; exit 1 }
}
```

프로그램 기능이 바뀌어 사용자 가이드에 영향이 있으면 PDF도 최신화한다.

```powershell
python work\create_user_guide_pdf.py
```

PDF 렌더링 검증은 Poppler `pdftoppm.exe`를 사용한다. 이 프로젝트에서 반복 사용한 위치는 다음이다.

```text
C:\Users\hm\AppData\Local\Microsoft\WinGet\Packages\oschwartz10612.Poppler_Microsoft.Winget.Source_8wekyb3d8bbwe\poppler-24.08.0\Library\bin\pdftoppm.exe
C:\Users\hm\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\poppler\Library\bin\pdftoppm.exe
```

## 6. 런처 EXE 빌드

PyInstaller spec을 사용해 런처 EXE를 새 버전 폴더에 빌드한다.

```powershell
python -m PyInstaller .\work\pyinstaller_spec\PcCafeLauncher.spec `
  --distpath .\outputs\PcCafeLauncher_EXE_v<version> `
  --workpath .\work\pyinstaller_build_v<version> `
  --noconfirm `
  --clean
```

예:

```powershell
python -m PyInstaller .\work\pyinstaller_spec\PcCafeLauncher.spec `
  --distpath .\outputs\PcCafeLauncher_EXE_v0.1.12 `
  --workpath .\work\pyinstaller_build_v0.1.12 `
  --noconfirm `
  --clean
```

## 7. 표준 설치 EXE 빌드

표준 설치 파일은 Inno Setup 기반이다. `work\build_standard_installer.ps1`가 최신 `outputs\PcCafeLauncher_EXE_v*` 런처 EXE를 payload로 복사하고, README/PDF와 `THIRD_PARTY_NOTICES.md`도 함께 payload에 반영한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\work\build_standard_installer.ps1 `
  -Version <version> `
  -Channel stable
```

인증서가 준비된 경우에는 `-Sign`을 추가한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\work\build_standard_installer.ps1 `
  -Version <version> `
  -Channel stable `
  -Sign
```

서명 순서는 반드시 다음을 따른다.

1. payload의 `PcCafeLauncher.exe` 서명
2. Inno Setup으로 `PcCafeLauncher_Setup.exe` 생성
3. 생성된 설치 EXE 서명
4. 이후 ZIP 생성

인증서가 없는 개발 검증에서는 `-SkipMissingSigningCertificate`를 사용할 수 있지만, 정식 서명 릴리즈에서는 사용하지 않는다.

## 8. 릴리즈 노트 작성

다음 두 파일을 버전에 맞게 만든다.

- `work\release_notes_v<version>.md`
- `work\github_release_notes_v<version>.md`

릴리즈 노트에는 최소한 다음을 포함한다.

- 주요 변경 요약
- 패키지 포함/제외 기준
- 사용자 로컬 데이터 미포함 안내
- 현재 unsigned 상태라면 그 사실
- 업로드 자산명과 SHA256

## 9. 메인 ZIP 구성

메인 설치 ZIP 이름:

```text
outputs\PcCafeLauncher_Installer_Package_v<version>.zip
```

기본 포함 파일:

- `PcCafeLauncher_Setup.exe`
- `README.md`
- `PcCafeLauncher_User_Guide_KO.pdf`
- `PcCafeLauncher_Package_Changes.txt`
- `release_notes_v<version>.md`
- `THIRD_PARTY_NOTICES.md`
- `SHA256SUMS.txt`
- `SKIN_PACK_SPEC.md`
- `skin_pack_schema_v1.json`
- `RELEASE_CHANNELS.md`

`SHA256SUMS.txt`는 ZIP 내부 staging 파일 기준으로 생성한다. `verify_release_manifest.ps1`는 메인 ZIP 루트에 `THIRD_PARTY_NOTICES.md`가 없으면 검증을 실패시켜야 한다.

## 10. 릴리즈 manifest 생성과 검증

ZIP 생성 후 manifest를 만든다. manifest는 실제 배포 파일의 해시와 크기를 기록하므로 ZIP보다 나중에 생성한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\work\create_release_manifest.ps1 `
  -Version <version> `
  -Channel stable `
  -Tag v<version> `
  -OutputPath .\outputs\release_manifest_v<version>_stable.json
```

기본 검증:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\work\verify_release_manifest.ps1 `
  -ManifestPath .\outputs\release_manifest_v<version>_stable.json
```

정식 서명 릴리즈 검증:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\work\verify_release_manifest.ps1 `
  -ManifestPath .\outputs\release_manifest_v<version>_stable.json `
  -ReleaseGate
```

현재 인증서가 없으면 `-ReleaseGate`가 unsigned 자산을 차단하는 것이 정상이다.

## 11. 스모크 테스트

빌드된 런처 EXE가 바로 종료되지 않는지 최소 스모크를 수행한다.

```powershell
$exe = (Resolve-Path ".\outputs\PcCafeLauncher_EXE_v<version>\PcCafeLauncher.exe").Path
$proc = Start-Process -FilePath $exe -ArgumentList '--icon-only' -PassThru -WindowStyle Minimized
Start-Sleep -Seconds 4
if ($proc.HasExited) { throw "Launcher process exited early with code $($proc.ExitCode)" }
Stop-Process -Id $proc.Id -Force
```

설치 UI나 payload를 변경한 경우에는 `work\capture_standard_installer_smoke.py`로 설치 흐름 캡처도 수행한다. 이 스모크 테스트는 임시 설치 폴더의 `THIRD_PARTY_NOTICES.md`가 존재하고 `psutil` BSD 3-Clause 고지를 포함하는지도 검증한다.

## 12. GitHub 릴리즈 업로드

인증 확인:

```powershell
gh auth status
```

새 릴리즈 생성:

```powershell
gh release create v<version> `
  --repo chinnam97/PcCafeLauncher-project `
  --title "PC Cafe Launcher v<version>" `
  --notes-file .\work\github_release_notes_v<version>.md `
  .\outputs\PcCafeLauncher_Installer_Package_v<version>.zip `
  .\outputs\Skin_Installer_Pack_v0.1.8.zip `
  .\outputs\Color_Skin_Profile_Pack_v0.1.zip `
  .\outputs\release_manifest_v<version>_stable.json
```

스킨 설치팩과 색상팩은 메인 ZIP에 넣지 않고 별도 릴리즈 자산으로 올린다. 해당 파일이 변경되지 않았더라도 최신 릴리즈에서 사용자가 함께 받을 수 있도록 다시 첨부할 수 있다.

업로드 확인:

```powershell
gh release view v<version> --repo chinnam97/PcCafeLauncher-project --json url,assets
```

## 13. 바탕화면 복사

최종 ZIP과 manifest는 사용자가 바로 찾을 수 있도록 가능한 Desktop 경로에 복사한다.

대상 후보:

- `[Environment]::GetFolderPath('Desktop')`
- `C:\Users\hm\Desktop`
- `C:\Users\hm\OneDrive\Desktop`

## 14. 구버전 산출물 정리

패키징 성공 후 최신 버전만 남기고 구버전 산출물을 삭제한다.

삭제 가능 범위:

- `outputs\PcCafeLauncher_Installer_Package_v*.zip` 중 최신이 아닌 파일
- `outputs\release_manifest_v*.json` 중 최신이 아닌 파일
- `outputs\PcCafeLauncher_EXE_v*` 중 최신이 아닌 폴더
- `outputs\PcCafeLauncher_Installer_v*` 중 최신이 아닌 폴더
- `work\pyinstaller_build_v*` 중 최신이 아닌 폴더
- `work\zip_staging\PcCafeLauncher_Installer_Package_v*` 중 최신이 아닌 폴더
- 바탕화면의 구버전 관련 ZIP/manifest

삭제 금지:

- 소스 코드
- 사용자 데이터
- 설치 대상 폴더
- `work\installed_update_backups`
- 개별 스킨팩 최신 산출물

정리 후 삭제 수, 회수 용량, 남은 최신 산출물 경로를 `outputs\PcCafeLauncher_Package_Changes.txt`에 기록한다.

## 15. 변경 기록 업데이트

`outputs\PcCafeLauncher_Package_Changes.txt`에 다음 두 섹션을 누적한다.

1. `[Packaging] YYYY-MM-DD - v<version> ...`
   - 변경 내용
   - 패키지 반영 내용
   - 검증 결과

2. `[Release] YYYY-MM-DD - v<version> GitHub release and artifact cleanup`
   - GitHub 릴리즈 URL
   - 업로드 자산명
   - SHA256
   - 정리 결과

## 16. 최종 보고 형식

사용자에게는 한국어로 짧게 보고한다.

포함할 내용:

- 생성된 버전
- GitHub 릴리즈 URL
- 최종 ZIP 경로
- 바탕화면 복사 여부
- 검증 통과 여부
- unsigned 상태 여부
- 구버전 정리 수와 회수 용량

## 17. 자주 발생한 실수와 방지책

- ZIP을 만든 뒤 EXE 서명을 시도하지 않는다. ZIP 내부 실행 파일은 ZIP 전에 서명해야 한다.
- manifest는 ZIP 이후에 만든다.
- unsigned 상태에서 `-ReleaseGate`가 실패하는 것은 정상이다.
- PowerShell 출력이 깨져 보여도 파일은 UTF-8일 수 있다. `Get-Content -Encoding UTF8`로 확인한다.
- `rg` 검색 결과에 `work\zip_staging`의 과거 파일이 섞일 수 있으므로 최신 소스와 staging 복사본을 구분한다.
- Git 저장소가 아닌 작업 폴더일 수 있으므로 `git status`가 실패해도 패키징 자체의 blocker는 아니다.
