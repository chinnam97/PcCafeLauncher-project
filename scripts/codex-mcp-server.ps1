<#
.SYNOPSIS
  Codex를 MCP 서버로 실행/점검한다.

.DESCRIPTION
  Claude Desktop 같은 MCP 클라이언트가 stdio로 붙을 때는 stdout에 안내문이
  섞이면 연결이 깨질 수 있다. 평상시 서버 모드는 아무 안내문도 출력하지 않고
  codex-launch.ps1을 통해 실제 실행 가능한 Codex 바이너리만 실행한다.
#>

[CmdletBinding()]
param(
    [switch]$Inspect,
    [switch]$PrintCommand
)

$ErrorActionPreference = 'Stop'

$ScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Launcher = Join-Path $ScriptRoot 'codex-launch.ps1'
if (-not (Test-Path $Launcher)) {
    [Console]::Error.WriteLine("[codex-mcp-server] codex-launch.ps1을 찾을 수 없습니다: $Launcher")
    exit 1
}

if ($PrintCommand) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $Launcher '--version' *> $null
    if ($LASTEXITCODE -ne 0) {
        [Console]::Error.WriteLine("[codex-mcp-server] 실행 가능한 Codex 바이너리를 확인하지 못했습니다.")
        exit $LASTEXITCODE
    }
    Write-Output $Launcher
    exit 0
}

if ($Inspect) {
    $NpxCommand = Get-Command npx.cmd -ErrorAction SilentlyContinue
    if (-not $NpxCommand) {
        $NpxCommand = Get-Command npx -ErrorAction SilentlyContinue
    }
    if (-not $NpxCommand) {
        [Console]::Error.WriteLine("[codex-mcp-server] npx를 찾을 수 없습니다. Node.js 설치 후 다시 시도하세요.")
        exit 1
    }

    & $NpxCommand.Source -y '@modelcontextprotocol/inspector' powershell -NoProfile -ExecutionPolicy Bypass -File $Launcher mcp-server
    exit $LASTEXITCODE
}

& powershell -NoProfile -ExecutionPolicy Bypass -File $Launcher mcp-server
exit $LASTEXITCODE
