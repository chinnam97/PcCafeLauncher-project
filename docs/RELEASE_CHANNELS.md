# Release Channels and Code Signing

이 문서는 PC Cafe Launcher의 장기 배포 기준이다. 현재 인증서가 준비되지 않은 상태에서도 해시, manifest, 검증 절차를 먼저 운영하고, 인증서가 준비되면 같은 흐름에 코드 서명 단계를 추가한다.

## Channels

### stable

- 일반 사용자가 받는 기본 릴리즈다.
- GitHub 태그는 `v0.1.11`처럼 `v<version>` 형식을 사용한다.
- 메인 설치 패키지 이름은 `PcCafeLauncher_Installer_Package_v<version>.zip` 형식을 사용한다.
- 설치 프로그램의 기본 AppId, 설치 경로, 레지스트리 키는 기존 안정판과 동일하게 유지한다.

### beta

- 기능 검증용 릴리즈다.
- GitHub 태그는 `v0.1.12-beta` 또는 `v0.1.12-beta.1`처럼 `beta` 표시를 포함한다.
- 메인 설치 패키지 이름에도 `beta` 표시를 포함한다.
- Inno Setup 빌드 시 beta 채널은 안정판과 다른 AppId, 설치 폴더, 제거 레지스트리 키를 사용해야 한다.
- beta 빌드가 stable 설치 정보를 덮어쓰면 안 된다.

## Build Inputs

표준 설치 프로그램 빌드 스크립트는 채널 인자를 받는다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\build_standard_installer.ps1 -Version 0.1.11 -Channel stable
powershell -NoProfile -ExecutionPolicy Bypass -File work\build_standard_installer.ps1 -Version 0.1.12 -Channel beta
```

인증서가 준비된 릴리즈 빌드는 `-Sign`을 함께 사용한다. 이 경우 빌드 스크립트가 payload의 `PcCafeLauncher.exe`를 먼저 서명하고, Inno Setup으로 `PcCafeLauncher_Setup.exe`를 만든 뒤 설치 EXE도 다시 서명한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\build_standard_installer.ps1 `
  -Version 0.1.11 `
  -Channel stable `
  -Sign
```

stable 기본 출력 폴더:

```text
outputs/PcCafeLauncher_Installer_v0.1.11
```

beta 기본 출력 폴더:

```text
outputs/PcCafeLauncher_Installer_v0.1.12-beta
```

## Code Signing

실제 코드 서명을 하려면 Windows 코드 서명 인증서가 필요하다. 인증서가 없을 때 배포 manifest는 반드시 `unsigned`로 기록한다.

지원하는 인증서 입력:

- `PC_CAFE_SIGN_CERT_PATH`: PFX 인증서 경로
- `PC_CAFE_SIGN_CERT_PASSWORD`: PFX 비밀번호
- `PC_CAFE_SIGN_CERT_THUMBPRINT`: Windows 인증서 저장소의 인증서 thumbprint
- `PC_CAFE_TIMESTAMP_URL`: 타임스탬프 서버 URL. 기본값은 `http://timestamp.digicert.com`

개별 서명 예시:

```powershell
$env:PC_CAFE_SIGN_CERT_PATH = "D:\certs\pc-cafe-launcher.pfx"
$env:PC_CAFE_SIGN_CERT_PASSWORD = "..."
powershell -NoProfile -ExecutionPolicy Bypass -File work\sign_release_artifacts.ps1 `
  -Path outputs\PcCafeLauncher_EXE_v0.1.11\PcCafeLauncher.exe, outputs\PcCafeLauncher_Installer_v0.1.11\PcCafeLauncher_Setup.exe
```

서명 스크립트는 SHA-256 파일 다이제스트와 RFC3161 타임스탬프를 사용한다. 서명 후 `signtool verify /pa` 검증이 실패하면 작업을 실패 처리한다.

정식 릴리즈에서는 ZIP을 만든 뒤 서명하는 방식이 아니라, ZIP에 들어갈 실행 파일과 설치 파일을 먼저 서명해야 한다. ZIP 내부 실행 파일의 서명 상태는 manifest에 `embeddedExecutableSignatures`로 기록된다.

인증서가 없을 때는 다음처럼 명시적으로 건너뛸 수 있다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\sign_release_artifacts.ps1 `
  -Path outputs\PcCafeLauncher_Installer_v0.1.11\PcCafeLauncher_Setup.exe `
  -SkipMissingCertificate
```

이 경우 결과 파일은 서명되지 않으며, manifest에도 `unsigned`로 남아야 한다.

## Release Manifest

릴리즈 manifest는 실제 배포 파일의 크기, SHA256, 채널, 태그, 서명 상태를 기록한다. manifest는 서명 이후 생성하는 것이 원칙이다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\create_release_manifest.ps1 `
  -Version 0.1.11 `
  -Channel stable `
  -Tag v0.1.11
```

생성 파일 예시:

```text
outputs/release_manifest_v0.1.11_stable.json
```

manifest 스키마:

```text
pc-cafe-launcher-release-manifest/v1
```

서명 상태 값:

- `signed`: 모든 대상 실행 파일 서명이 유효하다.
- `unsigned`: 실행 파일이 서명되지 않았다.
- `mixed`: ZIP 내부 실행 파일의 서명 상태가 섞여 있다.
- `invalid`: 서명이 있으나 유효하지 않다.
- `not-applicable`: 실행 파일이 없는 자산이다.

## Verification Gates

릴리즈 업로드 전에는 manifest 검증을 통과해야 한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\verify_release_manifest.ps1 `
  -ManifestPath outputs\release_manifest_v0.1.11_stable.json
```

인증서 서명 릴리즈에서는 `-ReleaseGate`를 사용한다. 이 모드는 실행 파일이 들어 있는 자산이 `signed`가 아니면 실패한다. 실행 파일이 없는 자산은 `not-applicable` 상태로 통과할 수 있다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\verify_release_manifest.ps1 `
  -ManifestPath outputs\release_manifest_v0.1.11_stable.json `
  -ReleaseGate
```

개발 중 unsigned manifest를 점검할 때만 `-ReleaseGate` 없이 검증한다.

검증 기준:

- manifest 스키마가 `pc-cafe-launcher-release-manifest/v1`인지 확인한다.
- channel은 `stable` 또는 `beta`만 허용한다.
- stable 릴리즈에 `beta` 표시가 섞이면 실패한다.
- beta 릴리즈의 태그와 메인 설치 패키지 이름에는 `beta` 표시가 있어야 한다.
- manifest에 기록된 파일 크기와 실제 파일 크기가 같아야 한다.
- manifest의 SHA256과 실제 파일 바이트의 SHA256이 같아야 한다.
- ZIP 내부에 사용자 로컬 상태 파일이 포함되면 실패한다.
- 메인 설치 패키지 안에 `skins/` 폴더가 들어가면 실패한다.

## Blocked User Data

다음 항목은 일반 배포 패키지에 포함하면 안 된다.

- `launcher_apps.json`
- `launcher_skin.json`
- `installer_language.json`
- 개인 적용 `skins/` 폴더
- `__pycache__/`
- `work/installed_update_backups/`
- 임시 로그, 테스트 레지스트리 백업, 개인 바로가기 파일

스킨 설치 패키지는 `skins/` 경로를 포함할 수 있지만, 사용자 설정 JSON은 포함하면 안 된다.

## Current State

현재 프로젝트는 서명 준비형 배포 체계를 갖춘 상태다. 실제 코드 서명을 적용하려면 Windows 코드 서명 인증서와 타임스탬프 서버 정보를 준비하면 된다.
