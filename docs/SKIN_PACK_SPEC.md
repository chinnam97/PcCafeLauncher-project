# PC Cafe Launcher Skin Pack Spec v1

이 문서는 PC Cafe Launcher, Skin Installer, SkinForge 계열 편집기가 공통으로 사용하는 스킨 ZIP 규격이다. 기존 스킨 ZIP과의 호환성을 유지하기 위해 새 필드는 대부분 선택 사항이며, `schema` 문자열이 규격 버전 역할을 한다.

## ZIP 구조

권장 구조:

```text
skin_manifest.json
skins/
  patches/
    example_patch.json
  example/
    background.jpg
    main_frame.png
    detail_frame.png
    button.png
    button_hover.png
    button_pressed.png
    input.png
    input_focus.png
    list_selection.png
```

모든 스킨 파일 참조는 ZIP 내부의 `skins/` 아래를 가리켜야 한다. 절대 경로, `..`, 드라이브 경로, UNC 경로는 허용하지 않는다.

## Manifest

`skin_manifest.json`은 스킨 설치기가 가장 먼저 읽는 파일이다.

```json
{
  "schema": "pc-cafe-launcher-skin-bundle/v1",
  "name": "Example Skin",
  "version": "1.0.0",
  "compatibility": {
    "launcher": {
      "minVersion": "0.1.10",
      "maxVersion": null
    }
  },
  "contract": {
    "schemaId": "https://pc-cafe-launcher.local/schema/skin-pack-v1.json",
    "schemaVersion": 1,
    "bundleSchema": "pc-cafe-launcher-skin-bundle/v1",
    "patchSchema": "pc-cafe-launcher-skin-patch/v1"
  },
  "createdBy": {
    "name": "SkinForge",
    "version": "0.1.0"
  },
  "patch": {
    "path": "skins/patches/example_patch.json",
    "schema": "pc-cafe-launcher-skin-patch/v1"
  },
  "assets": {
    "files": {
      "background": "skins/example/background.jpg",
      "main_frame": "skins/example/main_frame.png",
      "detail_frame": "skins/example/detail_frame.png",
      "button": "skins/example/button.png",
      "button_hover": "skins/example/button_hover.png",
      "button_pressed": "skins/example/button_pressed.png",
      "input": "skins/example/input.png",
      "input_focus": "skins/example/input_focus.png",
      "list_selection": "skins/example/list_selection.png"
    },
    "required": ["background"],
    "optional": [
      "main_frame",
      "detail_frame",
      "button",
      "button_hover",
      "button_pressed",
      "input",
      "input_focus",
      "list_selection"
    ]
  },
  "settings": {
    "preset": "Midnight Blue",
    "accent": "#5fd9ff",
    "font_color": "#f7fbff",
    "background_image": "skins/example/background.jpg",
    "patch_file": "skins/patches/example_patch.json",
    "overlay": 34,
    "panel_opacity": 74
  }
}
```

필드 기준:

- `schema`: 생략 가능하지만, 존재하면 `pc-cafe-launcher-skin-bundle/v1`이어야 한다.
- `version`: 스킨팩 콘텐츠 버전이다. `1.0.0` 형태의 semver 문자열을 권장한다.
- `compatibility.launcher.minVersion`: 적용 가능한 최소 런처 버전이다.
- `compatibility.launcher.maxVersion`: 특정 버전까지만 지원할 때 사용한다. 제한이 없으면 생략하거나 `null`로 둔다.
- `contract`: SkinForge와 런처가 같은 규격을 보고 있는지 확인하는 계약 메타데이터다. 현대화된 v1 스킨팩은 manifest와 patch 모두 같은 값을 포함해야 한다.
- `contract.schemaVersion`: 현재 값은 정수 `1`이다.
- `contract.bundleSchema`: `pc-cafe-launcher-skin-bundle/v1`이어야 한다.
- `contract.patchSchema`: `pc-cafe-launcher-skin-patch/v1`이어야 한다.
- `patch.path`: 실제 UI 패치 JSON 경로다. 기존 호환성을 위해 `settings.patch_file`도 계속 지원한다.
- `assets.files`: 편집기와 설치기가 참고할 자산 목록이다.
- `assets.required`: 설치 시 반드시 ZIP 안에 존재해야 하는 자산 키 목록이다.
- `assets.optional`: 없어도 설치 가능한 자산 키 목록이다.
- `settings`: 런처의 `launcher_skin.json`에 적용할 기본 설정이다.

`patch.path`와 `settings.patch_file`을 동시에 사용하면 두 값은 같아야 한다.

## Patch

패치 JSON은 실제 런처 UI에 영향을 주는 팔레트, 자산, UI 토큰을 담는다.

```json
{
  "schema": "pc-cafe-launcher-skin-patch/v1",
  "name": "Example Skin",
  "version": "1.0.0",
  "concept": "Short concept description",
  "compatibility": {
    "launcher": {
      "minVersion": "0.1.10"
    }
  },
  "contract": {
    "schemaId": "https://pc-cafe-launcher.local/schema/skin-pack-v1.json",
    "schemaVersion": 1,
    "bundleSchema": "pc-cafe-launcher-skin-bundle/v1",
    "patchSchema": "pc-cafe-launcher-skin-patch/v1"
  },
  "createdBy": {
    "name": "SkinForge",
    "version": "0.1.0"
  },
  "settings": {
    "preset": "Midnight Blue",
    "accent": "#5fd9ff",
    "font_color": "#f7fbff",
    "background_image": "skins/example/background.jpg",
    "overlay": 34,
    "panel_opacity": 74
  },
  "palette": {
    "base": "#061424",
    "panel": "#0b2238",
    "panel_alt": "#071827",
    "border": "#70d9ff",
    "text": "#f7fbff",
    "muted": "#bfdceb",
    "button": "#153d62",
    "button_hover": "#1f628f",
    "selection": "#187ebe",
    "accent": "#5fd9ff"
  },
  "assets": {
    "background": "skins/example/background.jpg",
    "main_frame": "skins/example/main_frame.png"
  },
  "ui": {
    "panel_radius": 16,
    "button_radius": 12
  }
}
```

빈 문자열 자산 값은 해당 자산을 의도적으로 사용하지 않는다는 뜻이다.

## Legacy Compatibility

v1 설치기는 다음 레거시 형태도 계속 지원한다.

- `skin_manifest.json`에 `schema`, `name`, `settings`만 있는 ZIP
- `settings.patch_file`만으로 패치 파일을 지정하는 ZIP
- `version`, `compatibility`, `assets`, `patch` 메타데이터가 없는 ZIP

단, 새 메타데이터가 존재하는 경우에는 스키마 문자열, semver 형식, 경로 안전성, 필수 파일 존재 여부를 검증한다.
SkinForge 직접 적용과 현재 배포용 ZIP 검증에서는 `contract.schemaVersion`까지 확인하므로, 새로 생성하거나 재배포하는 스킨팩에는 반드시 contract 블록을 넣는다.
