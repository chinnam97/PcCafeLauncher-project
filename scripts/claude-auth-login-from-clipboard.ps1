<#
.SYNOPSIS
  Claude Code OAuth 코드를 콘솔 붙여넣기 없이 클립보드에서 전달한다.

.USAGE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\claude-auth-login-from-clipboard.ps1

.DESCRIPTION
  `claude auth login`이 "Paste code here" 프롬프트에서 콘솔 붙여넣기를
  받지 못할 때 사용한다. 브라우저 인증 후 받은 코드를 클립보드에 복사하고
  이 스크립트의 안내에 따라 Enter를 누르면, 코드 값을 출력하지 않고
  Claude CLI의 stdin으로 전달한다.
#>

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

try {
    $utf8NoBom = [Text.UTF8Encoding]::new($false)
    [Console]::InputEncoding = $utf8NoBom
    [Console]::OutputEncoding = $utf8NoBom
    $OutputEncoding = $utf8NoBom
    cmd /c chcp 65001 > $null
} catch {}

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
    [Console]::Error.WriteLine('[claude-auth] 실행 가능한 Claude Code claude.exe를 찾을 수 없습니다.')
    exit 1
}

Write-Host '[1/3] Starting Claude auth login. A browser window may open.' -ForegroundColor Cyan

$startInfo = [System.Diagnostics.ProcessStartInfo]::new()
$startInfo.FileName = $ClaudeCommand
$startInfo.UseShellExecute = $false
$startInfo.RedirectStandardInput = $true
$startInfo.RedirectStandardOutput = $true
$startInfo.RedirectStandardError = $true
$startInfo.CreateNoWindow = $false
$startInfo.Arguments = 'auth login'

$process = [System.Diagnostics.Process]::new()
$process.StartInfo = $startInfo

$outputAction = {
    if ($EventArgs.Data) {
        Write-Host $EventArgs.Data
    }
}
$errorAction = {
    if ($EventArgs.Data) {
        Write-Host $EventArgs.Data -ForegroundColor DarkYellow
    }
}

$null = Register-ObjectEvent -InputObject $process -EventName OutputDataReceived -Action $outputAction
$null = Register-ObjectEvent -InputObject $process -EventName ErrorDataReceived -Action $errorAction

$null = $process.Start()
$process.BeginOutputReadLine()
$process.BeginErrorReadLine()

Write-Host ''
Write-Host '[2/3] Complete auth in the browser, then copy the returned code to clipboard.' -ForegroundColor Yellow
Write-Host '      Press Enter here after the code is copied. The code will not be printed.' -ForegroundColor DarkGray
$null = Read-Host 'Press Enter when ready'

$code = (Get-Clipboard -Raw).Trim()
if (-not $code) {
    [Console]::Error.WriteLine('[claude-auth] Clipboard is empty. Copy the code and run this script again.')
    try { $process.Kill() } catch {}
    exit 1
}

Write-Host '[3/3] Sending clipboard code to Claude CLI.' -ForegroundColor Cyan
$process.StandardInput.WriteLine($code)
$process.StandardInput.Flush()
$process.StandardInput.Close()

$process.WaitForExit()
exit $process.ExitCode
