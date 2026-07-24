<#
.SYNOPSIS
  Claude + Codex 협업 환경 1회성 부트스트랩 (Windows / PowerShell).

.DESCRIPTION
  - 사전 도구(git, Node/npm) 확인
  - Codex CLI 설치 확인 및 설치 안내
  - git 저장소 초기화 + 사용자 신원 확인 + 최초 커밋 (아직 저장소가 아니면)
  - 기존 .git 무결성 확인(문제 시 보존하고 복구 안내)
  - 협업 스크립트 사용법 안내

.USAGE
  프로젝트 루트에서:
    powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1
#>

[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'

# 한글 출력이 깨지지 않도록 콘솔 인코딩을 UTF-8 로.
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new() } catch {}

function Test-Cmd([string]$name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

Write-Host "=== PC Cafe Launcher : Claude+Codex 협업 부트스트랩 ===" -ForegroundColor Cyan

# 1) git
if (-not (Test-Cmd git)) {
    Write-Host "[X] git 이 없습니다. https://git-scm.com/download/win 에서 설치 후 다시 실행하세요." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] git: $(git --version)" -ForegroundColor Green

# 2) Node / npm (codex npm 설치 경로용)
$hasNpm = Test-Cmd npm
if ($hasNpm) { Write-Host "[OK] npm: $(npm --version)" -ForegroundColor Green }
else { Write-Host "[!] npm 없음. Node.js 설치 필요: winget install OpenJS.NodeJS.LTS" -ForegroundColor Yellow }

# 3) Codex CLI
if (Test-Cmd codex) {
    Write-Host "[OK] codex: $(codex --version)" -ForegroundColor Green
} else {
    Write-Host "[!] codex CLI 가 없습니다. 아래로 설치하세요:" -ForegroundColor Yellow
    Write-Host "      npm install -g @openai/codex"
    Write-Host "      (npm 이 없으면 먼저: winget install OpenJS.NodeJS.LTS → 새 창)"
    if ($hasNpm) {
        $ans = Read-Host "지금 npm 으로 codex 를 설치할까요? (y/N)"
        if ($ans -eq 'y') {
            npm install -g '@openai/codex'
            Write-Host "[OK] codex 설치 시도 완료." -ForegroundColor Green
        }
    }
    Write-Host "  설치 후 최초 1회 'codex' 를 실행해 ChatGPT 계정 또는 API 키로 로그인하세요." -ForegroundColor Yellow
}

# 4) git 저장소 초기화
$isRepo = $false
try { git rev-parse --is-inside-work-tree 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $isRepo = $true } } catch {}

# 깨졌거나 미완성인 .git은 이력 보존을 위해 자동 삭제하지 않는다.
if (-not $isRepo -and (Test-Path '.git')) {
    throw @"
기존 .git 폴더가 있지만 git 저장소로 읽을 수 없습니다.
커밋 이력 손실을 막기 위해 자동 삭제하지 않았습니다.
먼저 프로젝트를 복사해 백업한 뒤 'git fsck --full' 결과를 확인하고 수동으로 복구하세요.
"@
}

# git 신원 확인 (없으면 커밋이 실패한다)
function Ensure-GitIdentity {
    $email = (git config user.email)
    if (-not $email) {
        $email = Read-Host "git user.email 설정 (엔터=collab@local)"
        if (-not $email) { $email = 'collab@local' }
        git config user.email $email
    }
    $name = (git config user.name)
    if (-not $name) {
        $name = Read-Host "git user.name 설정 (엔터=Collab)"
        if (-not $name) { $name = 'Collab' }
        git config user.name $name
    }
    Write-Host "[OK] git 신원: $(git config user.name) <$(git config user.email)>" -ForegroundColor Green
}

if (-not $isRepo) {
    Write-Host "`n[*] git 저장소를 초기화합니다..." -ForegroundColor Cyan
    git init | Out-Null
    git symbolic-ref HEAD refs/heads/main 2>$null
    git config core.autocrlf false
    Ensure-GitIdentity
    git add -A
    git commit -m "chore: 초기 커밋 + Claude/Codex 협업 환경 구성" | Out-Null
    Write-Host "[OK] 저장소 초기화 및 최초 커밋 완료 (브랜치: main)" -ForegroundColor Green
} else {
    Write-Host "[OK] 이미 git 저장소입니다." -ForegroundColor Green
    Ensure-GitIdentity
    # 커밋이 하나도 없으면(HEAD unborn) 최초 커밋을 만든다.
    git rev-parse --verify --quiet HEAD | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[*] 커밋이 없어 최초 커밋을 생성합니다..." -ForegroundColor Cyan
        git add -A
        git commit -m "chore: 초기 커밋 + Claude/Codex 협업 환경 구성" | Out-Null
        Write-Host "[OK] 최초 커밋 완료." -ForegroundColor Green
    }
}

Write-Host "`n=== 준비 완료 ===" -ForegroundColor Cyan
Write-Host "다음 단계:"
Write-Host "  1) scripts\codex-collab.ps1 new codex/<작업>      # worktree 생성"
Write-Host "  2) scripts\codex-collab.ps1 exec codex/<작업> `"<지시서>`"  # Codex 위임"
Write-Host "  3) scripts\codex-collab.ps1 diff codex/<작업>     # 리뷰"
Write-Host "  4) scripts\codex-collab.ps1 merge codex/<작업>    # main 병합"
Write-Host "`n자세한 내용: docs\CODEX_COLLAB_GUIDE.md"
