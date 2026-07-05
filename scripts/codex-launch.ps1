<#
.SYNOPSIS
  Claude 데스크톱 MCP 커넥터용 Codex 런처.

.DESCRIPTION
  Windows 스토어 앱 실행 별칭(%LOCALAPPDATA%\Microsoft\WindowsApps\codex)은
  셸 없이 직접 실행되면 "Access is denied" 로 실패한다. 이 런처는 실제 실행
  가능한 codex 바이너리(npm 전역 codex.cmd 등)를 찾아 전달된 인자로 실행한다.
  Claude 데스크톱은 이 스크립트를 'mcp-server' 인자와 함께 호출한다.

.USAGE
  단독 점검:  powershell -ExecutionPolicy Bypass -File scripts\codex-launch.ps1 --version
#>

$ErrorActionPreference = 'Stop'

function Resolve-Codex {
    $cands = @()
    # 1) npm 전역 prefix 의 codex.cmd (가장 확실, WindowsApps 별칭 아님)
    try {
        $prefix = (& npm prefix -g 2>$null)
        if ($prefix) {
            $p = $prefix.Trim()
            $cands += (Join-Path $p 'codex.cmd')
            $cands += (Join-Path $p 'codex')
        }
    } catch {}
    # 2) PATH 상의 codex 후보 중 WindowsApps 별칭 스텁이 아닌 것
    try {
        foreach ($c in (Get-Command codex -All -ErrorAction SilentlyContinue)) {
            if ($c.Source -and $c.Source -notmatch 'WindowsApps') { $cands += $c.Source }
        }
    } catch {}
    foreach ($c in $cands) { if ($c -and (Test-Path $c)) { return $c } }
    return $null
}

$codex = Resolve-Codex
if (-not $codex) {
    [Console]::Error.WriteLine("[codex-launch] 실행 가능한 codex 바이너리를 찾을 수 없습니다 (WindowsApps 별칭 제외). 'npm install -g @openai/codex' 를 확인하세요.")
    exit 1
}

# 찾은 실제 바이너리로 전달 인자(예: mcp-server)를 그대로 실행. stdio 는 그대로 통과된다.
& $codex @args
exit $LASTEXITCODE
