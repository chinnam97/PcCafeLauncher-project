<#
.SYNOPSIS
  Claude 주도 + Codex 협업을 위한 git worktree 헬퍼.

.DESCRIPTION
  각 작업을 저장소 바깥의 별도 worktree(= 별도 브랜치)에서 병렬로 진행하고,
  리뷰 후 main 에 병합하는 워크플로우를 자동화한다.

  worktree 위치:  <저장소>\..\<저장소이름>-worktrees\<브랜치 안전이름>

.USAGE
  scripts\codex-collab.ps1 list
  scripts\codex-collab.ps1 new    codex/steam-refresh [-Base main]
  scripts\codex-collab.ps1 path   codex/steam-refresh
  scripts\codex-collab.ps1 exec   codex/steam-refresh "<Codex 작업 지시서>"
  scripts\codex-collab.ps1 diff   codex/steam-refresh [-Base main]
  scripts\codex-collab.ps1 merge  codex/steam-refresh [-Base main] [-KeepTree]
  scripts\codex-collab.ps1 clean  codex/steam-refresh [-Force]

.NOTES
  - 브랜치 이름에 꺾쇠괄호 < > 를 넣지 말 것 (자리표시자 표기일 뿐).
  - 실행 정책으로 막히면:  powershell -ExecutionPolicy Bypass -File scripts\codex-collab.ps1 ...
  - exec(위임)에는 Codex CLI 설치가 필요하다. scripts\bootstrap.ps1 참고.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('list', 'new', 'path', 'exec', 'diff', 'merge', 'clean')]
    [string]$Command,

    [Parameter(Position = 1)]
    [string]$Branch,

    [Parameter(Position = 2)]
    [string]$Prompt,

    [string]$Base = 'main',
    [switch]$KeepTree,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new() } catch {}

function Get-RepoRoot {
    $root = (git rev-parse --show-toplevel 2>$null)
    if (-not $root) { throw "git 저장소가 아닙니다. 먼저 scripts\bootstrap.ps1 을 실행하세요." }
    return $root.Trim()
}

function Get-SafeName([string]$name) {
    return ($name -replace '[\\/:*?"<>|]', '-')
}

function Get-TreeRoot([string]$repoRoot) {
    $parent = Split-Path -Parent $repoRoot
    $leaf = Split-Path -Leaf $repoRoot
    return (Join-Path $parent "$leaf-worktrees")
}

function Get-TreePath([string]$repoRoot, [string]$branch) {
    $treeRoot = [IO.Path]::GetFullPath((Get-TreeRoot $repoRoot))
    $treePath = [IO.Path]::GetFullPath((Join-Path $treeRoot (Get-SafeName $branch)))
    $rootPrefix = $treeRoot.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
    if (-not $treePath.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "worktree 경로가 허용된 루트를 벗어납니다: $treePath"
    }
    return $treePath
}

function Assert-ValidBranchName([string]$name, [string]$label) {
    if (-not $name) { throw "$label 이름이 필요합니다." }
    if (($name -split '/') | Where-Object { $_ -in @('.', '..') }) {
        throw "$label 이름에 '.' 또는 '..' 경로 구성요소를 사용할 수 없습니다: $name"
    }
    git check-ref-format --branch $name 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "유효하지 않은 $label 이름입니다: $name" }
}

function Test-RegisteredWorktree([string]$tree) {
    $expected = [IO.Path]::GetFullPath($tree).TrimEnd('\', '/')
    $registered = git worktree list --porcelain |
        Where-Object { $_ -like 'worktree *' } |
        ForEach-Object { [IO.Path]::GetFullPath($_.Substring(9)).TrimEnd('\', '/') }
    return [bool]($registered | Where-Object { $_.Equals($expected, [StringComparison]::OrdinalIgnoreCase) })
}

function Assert-RegisteredWorktree([string]$tree) {
    if (-not (Test-RegisteredWorktree $tree)) {
        throw "등록된 git worktree가 아닙니다. 자동 삭제하지 않습니다: $tree"
    }
}

function Require-Branch {
    if (-not $Branch) { throw "브랜치 이름이 필요합니다. 예: scripts\codex-collab.ps1 $Command codex/my-task" }
    if ($Branch -match '[<>]') { throw "브랜치 이름에 꺾쇠괄호(< >)를 넣지 마세요. 실제 이름을 쓰세요. 예: codex/steam-refresh" }
    Assert-ValidBranchName $Branch '브랜치'
}

$repoRoot = Get-RepoRoot
Set-Location $repoRoot

# main 에 커밋이 있어야 worktree 를 만들 수 있다.
function Assert-HasCommit {
    git rev-parse --verify --quiet HEAD | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "저장소에 커밋이 없습니다. 먼저 scripts\bootstrap.ps1 로 최초 커밋을 만드세요."
    }
}

switch ($Command) {

    'list' {
        Write-Host "== worktree 목록 ==" -ForegroundColor Cyan
        git worktree list
        Write-Host "`n== 브랜치 목록 ==" -ForegroundColor Cyan
        git branch -vv
    }

    'new' {
        Require-Branch
        Assert-ValidBranchName $Base '기준 브랜치'
        Assert-HasCommit
        $tree = Get-TreePath $repoRoot $Branch
        if (Test-Path $tree) { throw "이미 worktree 폴더가 존재합니다: $tree  (정리: scripts\codex-collab.ps1 clean $Branch)" }
        New-Item -ItemType Directory -Force -Path (Get-TreeRoot $repoRoot) | Out-Null

        $exists = (git branch --list $Branch)
        if ($exists) {
            git worktree add $tree $Branch
        } else {
            git worktree add -b $Branch $tree $Base
        }
        Write-Host "`n생성됨: $Branch" -ForegroundColor Green
        Write-Host "경로:   $tree"
        Write-Host "다음:   scripts\codex-collab.ps1 exec $Branch `"<지시서>`""
    }

    'path' {
        Require-Branch
        Write-Output (Get-TreePath $repoRoot $Branch)
    }

    'exec' {
        Require-Branch
        if (-not $Prompt) { throw "Codex 에 전달할 지시서가 필요합니다 (세 번째 인자)." }
        $tree = Get-TreePath $repoRoot $Branch
        if (-not (Test-Path $tree)) { throw "worktree 가 없습니다. 먼저 'new $Branch' 를 실행하세요." }
        Assert-RegisteredWorktree $tree
        if (-not (Get-Command codex -ErrorAction SilentlyContinue)) {
            throw "codex CLI 를 찾을 수 없습니다. scripts\bootstrap.ps1 로 설치하세요."
        }

        $fullPrompt = @"
너는 이 저장소의 구현 협업자(Codex)다. 시작 전 AGENTS.md 를 읽고 그 규칙을 반드시 따른다.
현재 worktree/브랜치($Branch) 안에서만 작업하고, 지시서 [범위] 밖 파일은 수정하지 않는다.

$Prompt
"@
        Write-Host "== Codex 위임 실행 (브랜치: $Branch) ==" -ForegroundColor Cyan
        Push-Location $tree
        try {
            codex exec --sandbox workspace-write $fullPrompt
        } finally {
            Pop-Location
        }
        Write-Host "`n완료. 리뷰:  scripts\codex-collab.ps1 diff $Branch" -ForegroundColor Green
    }

    'diff' {
        Require-Branch
        Assert-ValidBranchName $Base '기준 브랜치'
        Write-Host "== $Base...$Branch diff ==" -ForegroundColor Cyan
        git --no-pager diff "$Base...$Branch"
        Write-Host "`n== 커밋 로그 ==" -ForegroundColor Cyan
        git --no-pager log --oneline "$Base..$Branch"
    }

    'merge' {
        Require-Branch
        Assert-ValidBranchName $Base '기준 브랜치'
        $tree = Get-TreePath $repoRoot $Branch

        if (Test-Path $tree) {
            Assert-RegisteredWorktree $tree
            $dirty = (git -C $tree status --porcelain)
            if ($dirty) { throw "worktree 에 커밋되지 않은 변경이 있습니다. 먼저 커밋하세요:`n$dirty" }
        }

        git checkout $Base
        git merge --no-ff $Branch -m "Merge $Branch into $Base"
        Write-Host "`n병합 완료: $Branch -> $Base" -ForegroundColor Green

        if (-not $KeepTree) {
            if (Test-Path $tree) { git worktree remove $tree }
            git branch -d $Branch
            Write-Host "worktree 및 브랜치 정리 완료." -ForegroundColor Green
        }
    }

    'clean' {
        Require-Branch
        $tree = Get-TreePath $repoRoot $Branch
        if (Test-Path $tree) {
            Assert-RegisteredWorktree $tree
            $dirty = (git -C $tree status --porcelain)
            if ($dirty -and -not $Force) {
                throw "worktree 에 커밋되지 않은 변경이 있습니다. 보존을 위해 정리를 중단합니다. 확인 후 -Force를 명시하세요:`n$dirty"
            }
            if ($Force) {
                git worktree remove --force $tree
            } else {
                git worktree remove $tree
            }
            if ($LASTEXITCODE -ne 0) { throw "git worktree remove가 실패했습니다: $tree" }
        }
        git worktree prune
        Write-Host "정리 완료: $Branch" -ForegroundColor Green
    }
}
