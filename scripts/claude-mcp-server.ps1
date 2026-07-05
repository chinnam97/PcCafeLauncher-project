<#
.SYNOPSIS
  Claude Code를 Codex에서 호출할 MCP 서버로 실행한다.

.DESCRIPTION
  Claude Desktop/AppX 내부의 Claude Code 버전 폴더는 업데이트 시 바뀔 수 있다.
  이 래퍼는 최신 claude.exe를 찾아 stdio MCP 서버(`claude mcp serve`)로 실행한다.
  MCP stdio를 보호하기 위해 일반 서버 모드에서는 stdout 안내문을 출력하지 않는다.
#>

[CmdletBinding()]
param(
    [switch]$PrintCommand
)

$ErrorActionPreference = 'Stop'

if (-not $env:USERPROFILE) {
    $env:USERPROFILE = [Environment]::GetFolderPath('UserProfile')
}
if (-not $env:HOME) {
    $env:HOME = $env:USERPROFILE
}
if (-not $env:APPDATA) {
    $env:APPDATA = [Environment]::GetFolderPath('ApplicationData')
}
if (-not $env:LOCALAPPDATA) {
    $env:LOCALAPPDATA = [Environment]::GetFolderPath('LocalApplicationData')
}
if (-not $env:CLAUDE_CONFIG_DIR) {
    $env:CLAUDE_CONFIG_DIR = Join-Path $env:USERPROFILE '.claude'
}

function Resolve-ClaudeCode {
    $candidates = @()

    $claudeRoot = Join-Path $env:LOCALAPPDATA 'Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude-code'
    if (Test-Path $claudeRoot) {
        $candidates += Get-ChildItem -Path $claudeRoot -Recurse -Filter 'claude.exe' -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending |
            Select-Object -ExpandProperty FullName
    }

    try {
        foreach ($command in (Get-Command claude.exe -All -ErrorAction SilentlyContinue)) {
            if ($command.Source) {
                $candidates += $command.Source
            }
        }
    } catch {}

    foreach ($candidate in $candidates | Where-Object { $_ } | Select-Object -Unique) {
        if (Test-Path $candidate) {
            return $candidate
        }
    }

    return $null
}

$ClaudeCommand = Resolve-ClaudeCode
if (-not $ClaudeCommand) {
    [Console]::Error.WriteLine('[claude-mcp-server] 실행 가능한 Claude Code claude.exe를 찾을 수 없습니다.')
    exit 1
}

if ($PrintCommand) {
    Write-Output $ClaudeCommand
    exit 0
}

& $ClaudeCommand mcp serve
exit $LASTEXITCODE
